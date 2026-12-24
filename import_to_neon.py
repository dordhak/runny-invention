"""Copies backed-up JSON files into the Neon database.

    python import_to_neon.py runners.backup.json sessions.backup.json            (dry run, writes nothing)
    python import_to_neon.py runners.backup.json sessions.backup.json --apply    (really imports)

Problems are listed by position in the file (first runner = 1), never by name or TP number.
"""
import argparse
import json
import sys
from datetime import date, datetime

import db

STATUSES = ("pending", "pending_review", "verified", "rejected")


def clean_tp_id(value):
    return str(value or "").strip().lower().replace(" ", "")


def is_number(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def is_day(value):
    try:
        return date.fromisoformat(value).isoformat() == value
    except (TypeError, ValueError):
        return False


def is_time(value):
    try:
        return datetime.fromisoformat(value).tzinfo is not None
    except (TypeError, ValueError):
        return False


# Returns (runners, sessions, days, problems, notes). Problems block the import, notes don't.
def prepare(raw_runners, raw_sessions):
    problems, notes = [], []
    runners, sessions = {}, []

    for position, raw in enumerate(raw_runners, start=1):
        label = f"Runner {position}"
        tp_id = clean_tp_id(raw.get("tp_id"))
        distance = raw.get("distance", 0)
        runner = {
            "tp_id": tp_id,
            "name": str(raw.get("name") or "").strip(),
            "pace_choice": raw.get("pace_choice") or "Slow",
            "distance": distance,
            # Same fallback as the app: old records may only have distance
            "total_km": raw.get("total_km", distance),
            "session": raw.get("session", 0),
            "pacer": bool(raw.get("pacer", False)),
            "dates": list(dict.fromkeys(raw.get("dates") or [])),
            "runs": raw.get("runs") or {},
        }
        if not tp_id:
            problems.append(f"{label}: TP number is missing")
            continue
        if tp_id in runners:
            problems.append(f"{label}: same TP number as an earlier runner")
            continue
        if not runner["name"]:
            problems.append(f"{label}: name is missing")
        for field in ("distance", "total_km", "session"):
            if not is_number(runner[field]):
                problems.append(f"{label}: {field} is not a whole number")
        for field in ("total_km", "dates", "pacer"):
            if field not in raw:
                notes.append(f"{label}: {field} is missing, using the default")
        if runner["pace_choice"] not in ("Fast", "Medium", "Slow"):
            notes.append(f"{label}: unknown pace group, the app shows it under Slow until their next check-in")
        for day, run in runner["runs"].items():
            if day not in runner["dates"]:
                runner["dates"].append(day)
            if run.get("status", "pending") not in STATUSES:
                problems.append(f"{label}: unknown run status")
            for field in ("check_in_time", "finish_time", "verified_time"):
                if run.get(field) and not is_time(run[field]):
                    problems.append(f"{label}: {field} is not a valid time")
        if not all(is_day(day) for day in runner["dates"]):
            problems.append(f"{label}: has an invalid date")
        runners[tp_id] = runner

    days, listed, numbers, dates = [], set(), set(), set()
    for position, raw in enumerate(raw_sessions, start=1):
        label = f"Session {position}"
        club_session = {
            "session_number": raw.get("session_number"),
            "date": raw.get("date"),
            "location": raw.get("location") or "",
            "lat": raw.get("lat"),
            "lng": raw.get("lng"),
            "geofence_m": raw.get("geofence_m") or 200,
        }
        if not is_number(club_session["session_number"]) or club_session["session_number"] in numbers:
            problems.append(f"{label}: session number is missing or used twice")
        if not is_day(club_session["date"]) or club_session["date"] in dates:
            problems.append(f"{label}: date is invalid or used twice")
        if not club_session["location"]:
            problems.append(f"{label}: location is missing")
        numbers.add(club_session["session_number"])
        dates.add(club_session["date"])
        sessions.append(club_session)

        for attendee in raw.get("attendees") or []:
            runner = runners.get(clean_tp_id(attendee))
            if runner is None:
                problems.append(f"{label}: an attendee is not in the runners file")
                continue
            key = (runner["tp_id"], club_session["date"])
            if key in listed:
                continue
            listed.add(key)
            if club_session["date"] not in runner["dates"]:
                runner["dates"].append(club_session["date"])
                notes.append(f"{label}: an attendee had no check-in date for that day, adding it (no km change)")
            days.append((runner, club_session["date"], True))

    # Check-ins that aren't on any attendance list. Keep them, but don't add them to a session.
    unlisted = [(r, day, False) for r in runners.values() for day in r["dates"] if (r["tp_id"], day) not in listed]
    if unlisted:
        notes.append(f"{len(unlisted)} check-in dates are not on a session's attendance list, kept without a session")
    return list(runners.values()), sessions, days + unlisted, problems, notes


def summary(runners, sessions, days):
    return {
        "runners": len(runners),
        "sessions": len(sessions),
        "check-in days": len(days),
        "attendees": sum(1 for day in days if day[2]),
        "total km": sum(r["total_km"] for r in runners),
        "total sessions run": sum(r["session"] for r in runners),
    }


def database_summary(connection):
    row = connection.execute("""
        SELECT (SELECT count(*) FROM runners) AS "runners",
               (SELECT count(*) FROM sessions) AS "sessions",
               (SELECT count(*) FROM session_attendees) AS "check-in days",
               (SELECT count(session_id) FROM session_attendees) AS "attendees",
               (SELECT coalesce(sum(total_km), 0) FROM runners) AS "total km",
               (SELECT coalesce(sum(session_count), 0) FROM runners) AS "total sessions run"
    """).fetchone()
    return dict(row)


def main():
    parser = argparse.ArgumentParser(description="Copy backed-up JSON files into Neon. Writes nothing without --apply.")
    parser.add_argument("runners_file")
    parser.add_argument("sessions_file")
    parser.add_argument("--apply", action="store_true", help="really write to the database")
    args = parser.parse_args()

    with open(args.runners_file, encoding="utf-8") as file:
        raw_runners = json.load(file)
    with open(args.sessions_file, encoding="utf-8") as file:
        raw_sessions = json.load(file)

    runners, sessions, days, problems, notes = prepare(raw_runners, raw_sessions)
    for note in notes:
        print("Note:   ", note)
    for problem in problems:
        print("PROBLEM:", problem)
    if problems:
        sys.exit("\nNothing was imported. Fix the problems in the backup files, then try again.")

    expected = summary(runners, sessions, days)
    print("\nReady to import:")
    for name, value in expected.items():
        print(f"  {name}: {value}")

    if not args.apply:
        print("\nDry run only, nothing was written. Add --apply to import.")
        return

    with db.connect() as connection:
        print(f"\nDatabase: {connection.info.host}")
        # One transaction: either everything is imported or nothing is
        with connection.transaction():
            connection.execute("SELECT pg_advisory_xact_lock(%s)", (db.LOCK_ID,))
            if any(database_summary(connection).values()):
                sys.exit("Stopped: this database already has data in it. Nothing was imported.")
            db.write_sessions(connection, sessions)
            db.write_runners(connection, runners)
            db.write_days(connection, days)
            if database_summary(connection) != expected:
                sys.exit("Stopped: the database doesn't match the files. Nothing was imported.")
    print("Import finished, and the totals match your files.")


if __name__ == "__main__":
    main()
