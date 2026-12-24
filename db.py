# Saves and loads the club's data in Postgres (Neon).
# Everything comes back as the same dictionaries the JSON files used to hold,
# so app.py and the templates don't need to know about SQL.
import copy
import os
from contextlib import contextmanager
from datetime import timedelta, timezone

import psycopg
from dotenv import load_dotenv
from flask import g
from psycopg.rows import dict_row

# Reads .env on your laptop. On Vercel there is no .env, the variables are set in the dashboard.
load_dotenv()

# Malaysia is always UTC+8. Vercel's own clock is UTC.
CLUB_TZ = timezone(timedelta(hours=8))

# Any fixed number works, as long as every copy of the app uses the same one
LOCK_ID = 7255


def connect():
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set. Copy .env.example to .env and fill it in.")
    # prepare_threshold=None: Neon's pooler shares connections, so don't leave prepared statements on them
    return psycopg.connect(url, autocommit=True, row_factory=dict_row, prepare_threshold=None, connect_timeout=15)


# One connection per page request, kept in Flask's g
def get_connection():
    if "db_connection" not in g:
        g.db_connection = connect()
    return g.db_connection


def close_connection(error=None):
    connection = g.pop("db_connection", None)
    if connection is not None:
        connection.close()


# Use this around every load, change and save.
# Only one request at a time gets the lock, even across different copies of the app.
# If anything inside fails, none of it is saved.
@contextmanager
def transaction():
    connection = get_connection()
    with connection.transaction():
        connection.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_ID,))
        yield


def to_iso(moment):
    return moment.astimezone(CLUB_TZ).isoformat(timespec="seconds") if moment else None


# ---------------- Loading ----------------

def load_runner():
    connection = get_connection()
    runners = {}
    for row in connection.execute("SELECT * FROM runners ORDER BY id"):
        runners[row["tp_id"]] = {
            "tp_id": row["tp_id"],
            "name": row["name"],
            "pace_choice": row["pace_choice"],
            "distance": row["distance"],
            "total_km": row["total_km"],
            "session": row["session_count"],
            "pacer": row["pacer"],
            "dates": [],
            "runs": {},
        }
    for row in connection.execute("SELECT * FROM session_attendees ORDER BY run_date, id"):
        runner = runners.get(row["tp_id"])
        if runner is None:
            continue  # checked in between the two queries, the next page load will show them
        day = row["run_date"].isoformat()
        runner["dates"].append(day)
        # A verified row without a check-in time is an old date from before run validation
        if row["check_in_time"] is not None or row["status"] != "verified":
            runner["runs"][day] = {
                "status": row["status"],
                "distance": runner["distance"] if row["distance"] is None else row["distance"],
                "check_in_time": to_iso(row["check_in_time"]),
                "check_in_m": row["check_in_m"],
                "finish_time": to_iso(row["finish_time"]),
                "finish_m": row["finish_m"],
                "flags": row["flags"],
                "verified_time": to_iso(row["verified_time"]),
                "verified_by": row["verified_by"],
            }
    result = list(runners.values())
    # Remember what was loaded, so saving only writes what changed
    g.loaded_runners = {runner["tp_id"]: copy.deepcopy(runner) for runner in result}
    return result


def load_sessions():
    connection = get_connection()
    sessions = {}
    for row in connection.execute("SELECT * FROM sessions ORDER BY date"):
        sessions[row["id"]] = {
            "session_number": row["session_number"],
            "date": row["date"].isoformat(),
            "location": row["location"],
            "attendees": [],
            "lat": row["lat"],
            "lng": row["lng"],
            "geofence_m": row["geofence_m"],
        }
    for row in connection.execute(
        "SELECT session_id, tp_id FROM session_attendees WHERE session_id IS NOT NULL ORDER BY id"
    ):
        if row["session_id"] in sessions:
            sessions[row["session_id"]]["attendees"].append(row["tp_id"])
    return list(sessions.values())


# ---------------- Saving ----------------

def write_runners(connection, runners):
    with connection.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO runners (tp_id, name, pace_choice, distance, total_km, session_count, pacer)
            VALUES (%(tp_id)s, %(name)s, %(pace_choice)s, %(distance)s, %(total_km)s, %(session)s, %(pacer)s)
            ON CONFLICT (tp_id) DO UPDATE SET
                name = EXCLUDED.name,
                pace_choice = EXCLUDED.pace_choice,
                distance = EXCLUDED.distance,
                total_km = EXCLUDED.total_km,
                session_count = EXCLUDED.session_count,
                pacer = EXCLUDED.pacer
            """,
            runners,
        )


# days is a list of (runner, day, in_session). in_session links the row to that day's session.
def write_days(connection, days):
    rows = []
    for runner, day, in_session in days:
        run = (runner.get("runs") or {}).get(day) or {}
        rows.append({
            "tp_id": runner["tp_id"],
            "day": day,
            "session_day": day if in_session else None,
            "status": run.get("status", "pending" if run else "verified"),
            "distance": run.get("distance"),
            "check_in_time": run.get("check_in_time"),
            "check_in_m": run.get("check_in_m"),
            "finish_time": run.get("finish_time"),
            "finish_m": run.get("finish_m"),
            "flags": run.get("flags") or [],
            "verified_time": run.get("verified_time"),
            "verified_by": run.get("verified_by"),
        })
    with connection.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO session_attendees (
                tp_id, run_date, session_id, status, distance, check_in_time, check_in_m,
                finish_time, finish_m, flags, verified_time, verified_by)
            VALUES (
                %(tp_id)s, %(day)s, (SELECT id FROM sessions WHERE date = %(session_day)s::date),
                %(status)s, %(distance)s, %(check_in_time)s, %(check_in_m)s,
                %(finish_time)s, %(finish_m)s, %(flags)s, %(verified_time)s, %(verified_by)s)
            ON CONFLICT (tp_id, run_date) DO UPDATE SET
                status = EXCLUDED.status,
                distance = EXCLUDED.distance,
                check_in_time = EXCLUDED.check_in_time,
                check_in_m = EXCLUDED.check_in_m,
                finish_time = EXCLUDED.finish_time,
                finish_m = EXCLUDED.finish_m,
                flags = EXCLUDED.flags,
                verified_time = EXCLUDED.verified_time,
                verified_by = EXCLUDED.verified_by
            """,
            rows,
        )


def write_sessions(connection, sessions):
    with connection.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO sessions (session_number, date, location, lat, lng, geofence_m)
            VALUES (%(session_number)s, %(date)s, %(location)s, %(lat)s, %(lng)s, %(geofence_m)s)
            ON CONFLICT (date) DO UPDATE SET
                session_number = EXCLUDED.session_number,
                location = EXCLUDED.location,
                lat = EXCLUDED.lat,
                lng = EXCLUDED.lng,
                geofence_m = EXCLUDED.geofence_m
            """,
            sessions,
        )


# Saves runners that changed since load_runner(). A new check-in also records them at that day's session.
def save_runner(runners):
    loaded = g.get("loaded_runners", {})
    changed, days = [], []
    for runner in runners:
        before = loaded.get(runner["tp_id"])
        if runner == before:
            continue
        changed.append(runner)
        for day in runner.get("dates", []):
            run = (runner.get("runs") or {}).get(day)
            if before is None or day not in before["dates"] or run != before["runs"].get(day):
                days.append((runner, day, True))
    connection = get_connection()
    write_runners(connection, changed)
    write_days(connection, days)


# Saves one session's details. Attendees are not saved here, save_runner() records them.
def save_session(club_session):
    write_sessions(get_connection(), [club_session])
