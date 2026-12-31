# Planned runs: when check-in opens, what the pages show about the next runs, and planning new ones.
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode

import db
from club import DEFAULT_GEOFENCE_M, now, today_iso

OPENS_BEFORE = timedelta(hours=1)
REPEAT_WEEKS = (1, 2, 4, 8)

# The club ran for a long time before the website, so the landing page starts from these totals
# and adds every run held after COUNTED_TO. 81 runs of 5 km, and at least two of them were 10 km.
RUNS_SO_FAR = 81
KM_SO_FAR = 415
COUNTED_TO = "2026-12-31"
USUAL_KM = 5


# 18:00 becomes 6:00 pm. The space can't break, so "pm" never ends up alone on the next line.
def nice_time(moment):
    return f"{moment.hour % 12 or 12}:{moment:%M}\u00a0{'am' if moment.hour < 12 else 'pm'}"


# Returns HH:MM, or None if the box was left empty. Raises ValueError for anything else.
def read_time(value):
    return datetime.strptime(value, "%H:%M").strftime("%H:%M") if value else None


def starts_at(club_session):
    if not club_session.get("start_time"):
        return None
    return datetime.fromisoformat(f"{club_session['date']}T{club_session['start_time']}").replace(tzinfo=db.CLUB_TZ)


# Without a start time check-in is open all day. That is how an admin opens a run on the spot.
def checkin_open(club_session):
    if club_session is None or club_session.get("cancelled") or club_session["date"] != today_iso():
        return False
    start = starts_at(club_session)
    return start is None or now() >= start - OPENS_BEFORE


# Why nobody can check in right now, as (title, text)
def closed_reason(club_session):
    if club_session is None:
        return "Check-in isn't open yet", "An organiser needs to open today's session first."
    if club_session.get("cancelled"):
        return "Today's run is cancelled", "The next runs are on the Sessions page."
    return "Check-in isn't open yet", f"It opens at {nice_time(starts_at(club_session) - OPENS_BEFORE)}."


# A run belongs in the history once people can check in. Cancelled runs never do.
def was_held(club_session):
    if club_session.get("cancelled"):
        return False
    return club_session["date"] < today_iso() or checkin_open(club_session) or bool(club_session["attendees"])


# How many runs the club has held and how far they went, for the landing page
def club_totals(sessions):
    new_runs = sum(1 for s in sessions if s["date"] > COUNTED_TO and was_held(s))
    return {"runs": RUNS_SO_FAR + new_runs, "km": KM_SO_FAR + new_runs * USUAL_KM}


# What pages may show about a run. Only the venue's location is in here, never a runner's.
def describe(club_session):
    day = date.fromisoformat(club_session["date"])
    days = (day - now().date()).days
    start = starts_at(club_session)
    place = club_session["location"]
    if club_session["lat"] is not None and club_session["lng"] is not None:
        place = f"{club_session['lat']},{club_session['lng']}"
    return {
        "number": club_session["session_number"],
        "date": club_session["date"],
        "day": f"{day:%A} {day.day} {day:%B}",
        "when": {0: "today", 1: "tomorrow"}.get(days, f"in {days} days"),
        "time": nice_time(start) if start else None,
        "opens": nice_time(start - OPENS_BEFORE) if start else None,
        "location": club_session["location"],
        "map_url": "https://www.google.com/maps/search/?" + urlencode({"api": 1, "query": place}),
        "has_venue": club_session["lat"] is not None,
        "cancelled": bool(club_session.get("cancelled")),
    }


# Today's run and every later one, soonest first
def coming_up(sessions):
    return [describe(s) for s in sorted(sessions, key=lambda s: s["date"]) if s["date"] >= today_iso()]


# A calendar file that phones and computers can open. None if there is nothing to add.
def calendar_text(club_session):
    start = starts_at(club_session)
    if start is None or club_session.get("cancelled"):
        return None

    def utc(moment):
        return moment.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    location = club_session["location"]
    for character in "\\;,":  # these have a meaning in calendar files
        location = location.replace(character, "\\" + character)
    return "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Pacemaker Run Club//EN", "BEGIN:VEVENT",
        f"UID:{club_session['date']}@pacemaker-run-club", f"DTSTAMP:{utc(now())}", f"DTSTART:{utc(start)}",
        "DURATION:PT1H", "SUMMARY:Pacemaker Run Club", f"LOCATION:{location}", "END:VEVENT", "END:VCALENDAR", "",
    ])


# ---------------- Planning (admins) ----------------

def same_place(a, b):
    return a.strip().casefold() == b.strip().casefold()


# The saved location of a place the club has used before
def venue_details(sessions, location):
    for club_session in sorted(sessions, key=lambda s: s["date"], reverse=True):
        if same_place(club_session["location"], location) and club_session["lat"] is not None:
            return {name: club_session[name] for name in ("lat", "lng", "geofence_m")}
    return {"lat": None, "lng": None, "geofence_m": DEFAULT_GEOFENCE_M}


# After a venue's location is set, later runs at the same place get it too
def share_venue(sessions, club_session):
    if club_session["lat"] is None:
        return
    for later in sessions:
        if later["date"] > club_session["date"] and later["lat"] is None and same_place(later["location"], club_session["location"]):
            db.save_session({**later, **{name: club_session[name] for name in ("lat", "lng", "geofence_m")}})


# What the plan form starts on: a week after the last run, at the same time and place
def suggested_plan(sessions):
    if not sessions:
        return {"date": today_iso(), "start_time": "18:00", "location": "", "weeks": "1"}
    last = max(sessions, key=lambda s: s["date"])
    day = max(date.fromisoformat(last["date"]) + timedelta(weeks=1), now().date())
    return {"date": day.isoformat(), "start_time": last["start_time"] or "18:00", "location": last["location"], "weeks": "1"}


def count_runs(number):
    return f"{number} run{'' if number == 1 else 's'}"


# Plans one run, or the same weekday for a few weeks. Returns (message, error).
def plan_runs(form):
    location = " ".join(form.get("location", "").split())
    if not location or len(location) > 80 or not location.isprintable():
        return None, "Enter the meeting place, in 80 characters or fewer."
    try:
        first = date.fromisoformat(form.get("date", ""))
        start_time = read_time(form.get("start_time", ""))
        weeks = int(form.get("weeks", "1"))
    except ValueError:
        return None, "Choose a date and a start time."
    if start_time is None or weeks not in REPEAT_WEEKS:
        return None, "Choose a date and a start time."
    today = now().date()
    if not today <= first <= today + timedelta(days=365):
        return None, "Choose a date from today up to a year ahead."

    added = changed = kept = 0
    with db.transaction():
        sessions = db.load_sessions()
        by_day = {s["date"]: s for s in sessions}
        number = max((s["session_number"] for s in sessions), default=0)
        details = {"location": location, "start_time": start_time, "cancelled": False, **venue_details(sessions, location)}
        for week in range(weeks):
            day = (first + timedelta(weeks=week)).isoformat()
            existing = by_day.get(day)
            if existing is None:
                number += 1
                added += 1
                db.save_session({"session_number": number, "date": day, **details})
            elif existing["attendees"]:
                kept += 1  # runners already checked in there, so its place and time stay
            else:
                changed += 1
                db.save_session({**existing, **details})
    parts = [f"{count_runs(added)} planned"] * bool(added) + [f"{count_runs(changed)} updated"] * bool(changed)
    parts += [f"{count_runs(kept)} left alone because runners have checked in"] * bool(kept)
    return ", ".join(parts) + ".", None


# Cancels a planned run, or brings it back. Returns (message, error).
def set_cancelled(day, cancelled):
    with db.transaction():
        club_session = next((s for s in db.load_sessions() if s["date"] == day and day >= today_iso()), None)
        if club_session is None:
            return None, "That run wasn't found."
        if cancelled and club_session["attendees"]:
            return None, "Runners have already checked in, so this run can't be cancelled."
        db.save_session({**club_session, "cancelled": cancelled})
        name = describe(club_session)["day"]
    return (f"{name} is cancelled. Runners see that on the home page." if cancelled else f"{name} is back on."), None
