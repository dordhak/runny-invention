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
from psycopg.types.json import Jsonb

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
    # The photo comes from the runner's account, if they have one
    for row in connection.execute("""
        SELECT r.*, u.avatar_url, u.custom_avatar_path
        FROM runners r LEFT JOIN users u ON u.id = r.user_id
        ORDER BY r.id
    """):
        runners[row["tp_id"]] = {
            "tp_id": row["tp_id"],
            "name": row["name"],
            "pace_choice": row["pace_choice"],
            "distance": row["distance"],
            "total_km": row["total_km"],
            "session": row["session_count"],
            "pacer": row["pacer"],
            "avatar_url": row["avatar_url"],
            "custom_avatar_path": row["custom_avatar_path"],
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
            # get() keeps the site open if this code goes online before migration 002
            "start_time": row["start_time"].strftime("%H:%M") if row.get("start_time") else None,
            "cancelled": row.get("cancelled", False),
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
            INSERT INTO sessions (session_number, date, location, lat, lng, geofence_m, start_time, cancelled)
            VALUES (%(session_number)s, %(date)s, %(location)s, %(lat)s, %(lng)s, %(geofence_m)s, %(start_time)s, %(cancelled)s)
            ON CONFLICT (date) DO UPDATE SET
                session_number = EXCLUDED.session_number,
                location = EXCLUDED.location,
                lat = EXCLUDED.lat,
                lng = EXCLUDED.lng,
                geofence_m = EXCLUDED.geofence_m,
                start_time = EXCLUDED.start_time,
                cancelled = EXCLUDED.cancelled
            """,
            # Sessions from the old JSON files have neither
            [{"start_time": None, "cancelled": False, **club_session} for club_session in sessions],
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


# ---------------- Accounts ----------------

# Raised when something that must be unique already belongs to someone else
class AlreadyTaken(Exception):
    pass


# The account together with its runner. tp_id is empty until onboarding is finished.
# If someone deletes the runner in Neon, the profile counts as unfinished, so the member can set it up again.
def get_user(user_id):
    return get_connection().execute(
        """
        SELECT u.*, r.tp_id, r.total_km, r.session_count, COALESCE(r.pacer, FALSE) AS pacer,
               (u.profile_completed AND r.tp_id IS NOT NULL) AS profile_completed,
               EXISTS (SELECT 1 FROM session_attendees a WHERE a.tp_id = r.tp_id) AS has_checked_in
        FROM users u LEFT JOIN runners r ON r.user_id = u.id
        WHERE u.id = %s
        """,
        (user_id,),
    ).fetchone()


# Creates the account on the first login. Later logins update the email and Google photo only,
# so a name changed on the profile page is kept.
def save_google_login(google_sub, email, display_name, avatar_url):
    try:
        row = get_connection().execute(
            """
            INSERT INTO users (google_sub, email, display_name, avatar_url) VALUES (%s, %s, %s, %s)
            ON CONFLICT (google_sub) DO UPDATE SET
                email = EXCLUDED.email, avatar_url = EXCLUDED.avatar_url, updated_at = now()
            RETURNING id
            """,
            (google_sub, email, display_name, avatar_url),
        ).fetchone()
    except psycopg.errors.UniqueViolation:
        raise AlreadyTaken("email") from None
    return row["id"]


def set_role(user_id, role):
    get_connection().execute("UPDATE users SET role = %s, updated_at = now() WHERE id = %s", (role, user_id))


# Keeps the role column in step after an admin changes the pacer badge
def sync_pacer_role(tp_id):
    get_connection().execute(
        """
        UPDATE users u SET role = CASE WHEN r.pacer THEN 'pacer' ELSE 'runner' END, updated_at = now()
        FROM runners r WHERE r.user_id = u.id AND r.tp_id = %s AND u.role <> 'admin'
        """,
        (tp_id,),
    )


# Saves the profile, and creates the runner the first time.
# Raises AlreadyTaken if the TP number belongs to someone else: the database decides, so two people can't both get it.
def save_profile(user_id, profile):
    try:
        with transaction():
            connection = get_connection()
            connection.execute(
                """
                UPDATE users SET
                    display_name = %(display_name)s, default_pace_group = %(default_pace_group)s,
                    preferred_distance_km = %(preferred_distance_km)s, weekly_goal_km = %(weekly_goal_km)s,
                    custom_avatar_path = %(custom_avatar_path)s, phone = %(phone)s,
                    emergency_contact_name = %(emergency_contact_name)s,
                    emergency_contact_phone = %(emergency_contact_phone)s,
                    profile_completed = TRUE, updated_at = now()
                WHERE id = %(user_id)s
                """,
                {**profile, "user_id": user_id},
            )
            user = get_user(user_id)
            if user["tp_id"] is None:
                connection.execute(
                    "INSERT INTO runners (tp_id, name, pace_choice, user_id) VALUES (%s, %s, %s, %s)",
                    (profile["tp_id"], profile["display_name"], profile["default_pace_group"], user_id),
                )
            else:
                # After the first check-in the TP number is locked, whatever the form says
                tp_id = user["tp_id"] if user["has_checked_in"] else profile["tp_id"]
                connection.execute(
                    "UPDATE runners SET tp_id = %s, name = %s WHERE user_id = %s",
                    (tp_id, profile["display_name"], user_id),
                )
    except psycopg.errors.UniqueViolation:
        raise AlreadyTaken("tp_id") from None


# Private details for the admin search page, by TP number.
# They are kept out of load_runner(), so a public page can't show them by mistake.
def load_private_details():
    rows = get_connection().execute("""
        SELECT r.tp_id, u.email, u.phone, u.emergency_contact_name, u.emergency_contact_phone
        FROM runners r JOIN users u ON u.id = r.user_id
    """)
    return {row["tp_id"]: row for row in rows}


# ---------------- Photos (use services/avatar_storage.py, not these) ----------------

def save_avatar(key, content_type, data):
    get_connection().execute(
        "INSERT INTO avatars (key, content_type, data) VALUES (%s, %s, %s)", (key, content_type, data)
    )


def load_avatar(key):
    row = get_connection().execute("SELECT data, content_type FROM avatars WHERE key = %s", (key,)).fetchone()
    return (bytes(row["data"]), row["content_type"]) if row else None


def delete_avatar(key):
    get_connection().execute("DELETE FROM avatars WHERE key = %s", (key,))


# ---------------- One member's check-ins, and Strava ----------------

# Newest first. id is what strava_activities.matched_checkin_id points to.
def load_checkins(user_id):
    return get_connection().execute(
        """
        SELECT a.id, a.run_date, a.status, a.distance, a.check_in_time, a.finish_time, a.flags, s.location
        FROM session_attendees a
        JOIN runners r ON r.tp_id = a.tp_id
        LEFT JOIN sessions s ON s.id = a.session_id
        WHERE r.user_id = %s ORDER BY a.run_date DESC
        """,
        (user_id,),
    ).fetchall()


def get_strava_connection(user_id):
    return get_connection().execute("SELECT * FROM strava_connections WHERE user_id = %s", (user_id,)).fetchone()


# Replaces any older connection, for example a mock one. Its activities go too.
def save_strava_connection(user_id, tokens):
    try:
        with transaction():
            delete_strava(user_id)
            get_connection().execute(
                """
                INSERT INTO strava_connections (
                    user_id, strava_athlete_id, strava_is_mock, strava_access_token,
                    strava_refresh_token, strava_token_expires_at, strava_scope)
                VALUES (
                    %(user_id)s, %(strava_athlete_id)s, %(strava_is_mock)s, %(strava_access_token)s,
                    %(strava_refresh_token)s, %(strava_token_expires_at)s, %(strava_scope)s)
                """,
                {**tokens, "user_id": user_id},
            )
    except psycopg.errors.UniqueViolation:
        raise AlreadyTaken("strava_athlete_id") from None


def save_strava_tokens(user_id, tokens):
    get_connection().execute(
        """
        UPDATE strava_connections SET strava_access_token = %(strava_access_token)s,
            strava_refresh_token = %(strava_refresh_token)s, strava_token_expires_at = %(strava_token_expires_at)s
        WHERE user_id = %(user_id)s
        """,
        {**tokens, "user_id": user_id},
    )


# Strava refused our token, so the member has to connect again
def mark_strava_disconnected(user_id):
    get_connection().execute("UPDATE strava_connections SET strava_connected = FALSE WHERE user_id = %s", (user_id,))


def delete_strava(user_id):
    with transaction():
        get_connection().execute("DELETE FROM strava_activities WHERE user_id = %s", (user_id,))
        get_connection().execute("DELETE FROM strava_connections WHERE user_id = %s", (user_id,))


def load_strava_activities(user_id, is_mock):
    return get_connection().execute(
        "SELECT * FROM strava_activities WHERE user_id = %s AND is_mock = %s ORDER BY start_date DESC",
        (user_id, is_mock),
    ).fetchall()


# An activity that is already saved is updated, never added twice
def save_strava_activities(user_id, activities):
    with get_connection().cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO strava_activities (
                user_id, external_activity_id, name, sport_type, distance_m,
                moving_time_s, elapsed_time_s, start_date, is_mock, raw_payload)
            VALUES (
                %(user_id)s, %(external_activity_id)s, %(name)s, %(sport_type)s, %(distance_m)s,
                %(moving_time_s)s, %(elapsed_time_s)s, %(start_date)s, %(is_mock)s, %(raw_payload)s)
            ON CONFLICT (user_id, external_activity_id) DO UPDATE SET
                name = EXCLUDED.name, sport_type = EXCLUDED.sport_type, distance_m = EXCLUDED.distance_m,
                moving_time_s = EXCLUDED.moving_time_s, elapsed_time_s = EXCLUDED.elapsed_time_s,
                start_date = EXCLUDED.start_date, is_mock = EXCLUDED.is_mock, raw_payload = EXCLUDED.raw_payload
            """,
            [{**a, "user_id": user_id, "raw_payload": Jsonb(a["raw_payload"])} for a in activities],
        )


# matches is {activity id: check-in id}. Activities that aren't in it are unmatched.
def save_strava_matches(user_id, matches):
    connection = get_connection()
    connection.execute("UPDATE strava_activities SET matched_checkin_id = NULL WHERE user_id = %s", (user_id,))
    with connection.cursor() as cursor:
        cursor.executemany(
            "UPDATE strava_activities SET matched_checkin_id = %s WHERE id = %s AND user_id = %s",
            [(checkin_id, activity_id, user_id) for activity_id, checkin_id in matches.items()],
        )


def set_strava_synced(user_id):
    get_connection().execute("UPDATE strava_connections SET strava_last_synced_at = now() WHERE user_id = %s", (user_id,))
