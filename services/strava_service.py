# Everything that talks to Strava. The rest of the app only uses the functions below,
# so it never needs to know whether STRAVA_MODE is mock (made-up runs) or live (the real API).
# STRAVA_SETUP.md explains how to switch.
import os
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import requests
from cryptography.fernet import Fernet, InvalidToken
from flask import url_for

import db

AUTHORIZE_URL = "https://www.strava.com/oauth/authorize"
TOKEN_URL = "https://www.strava.com/oauth/token"
REVOKE_URL = "https://www.strava.com/oauth/revoke"
DEFAULT_API_BASE = "https://www.strava.com/api/v3"
SCOPE = "read,activity:read"

LIVE_SETTINGS = ["STRAVA_CLIENT_ID", "STRAVA_CLIENT_SECRET", "STRAVA_REDIRECT_URI", "STRAVA_TOKEN_KEY"]

RUN_TYPES = {"Run", "TrailRun"}

# The only parts of Strava's reply that are kept. Maps and start/end coordinates are left out on purpose:
# the club never stores where a runner was.
KEPT_FIELDS = [
    "id", "name", "type", "sport_type", "distance", "moving_time", "elapsed_time",
    "start_date", "start_date_local", "average_speed", "manual", "trainer",
]


class StravaError(Exception):
    """Strava didn't answer, or answered with an error. Trying again later may work."""


class StravaAccessError(StravaError):
    """Strava refused our token. The member has to connect again."""


# ---------------- Settings ----------------

def is_mock():
    return os.environ.get("STRAVA_MODE", "mock").strip().lower() != "live"


# Called when the app starts, so a bad setup stops it straight away instead of failing on a run night
def check_settings(logger):
    mode = os.environ.get("STRAVA_MODE", "mock").strip().lower()
    if mode not in ("mock", "live"):
        raise RuntimeError(f"STRAVA_MODE must be mock or live, not {mode!r}.")
    if mode == "mock":
        if os.environ.get("VERCEL"):
            logger.warning("STRAVA_MODE is mock on the live site. Only admins can see Strava, and its runs are made up.")
        return
    missing = [name for name in LIVE_SETTINGS if not os.environ.get(name, "").strip()]
    if missing:
        raise RuntimeError(f"STRAVA_MODE is live, but these are not set: {', '.join(missing)}. See STRAVA_SETUP.md.")
    try:
        Fernet(os.environ["STRAVA_TOKEN_KEY"])
    except ValueError:
        raise RuntimeError("STRAVA_TOKEN_KEY is not a valid key. STRAVA_SETUP.md shows how to make one.") from None


# ---------------- Tokens ----------------

# Live tokens are encrypted before they reach the database. Mock ones are only labels, so they stay readable.
def encrypt_token(token):
    return token if is_mock() else Fernet(os.environ["STRAVA_TOKEN_KEY"]).encrypt(token.encode()).decode()


def decrypt_token(token):
    if is_mock():
        return token
    try:
        return Fernet(os.environ["STRAVA_TOKEN_KEY"]).decrypt(token.encode()).decode()
    except InvalidToken:
        # STRAVA_TOKEN_KEY was changed since this member connected
        raise StravaAccessError("The saved token can't be read") from None


def token_fields(reply):
    return {
        "strava_access_token": encrypt_token(reply["access_token"]),
        "strava_refresh_token": encrypt_token(reply["refresh_token"]),
        "strava_token_expires_at": datetime.fromtimestamp(reply["expires_at"], timezone.utc),
    }


# ---------------- Live requests ----------------

# Replies and errors are never logged, because they can hold tokens
def call(method, url, **options):
    try:
        reply = requests.request(method, url, timeout=10, **options)
    except requests.RequestException:
        raise StravaError("Strava can't be reached") from None
    if reply.status_code in (400, 401, 403):
        raise StravaAccessError(f"Strava refused the request ({reply.status_code})")
    if not reply.ok:
        raise StravaError(f"Strava answered with an error ({reply.status_code})")
    return reply


def app_keys():
    return {"client_id": os.environ["STRAVA_CLIENT_ID"], "client_secret": os.environ["STRAVA_CLIENT_SECRET"]}


# Strava is moving its API to a new address in 2027. Set STRAVA_API_BASE when that happens.
def api_base():
    return os.environ.get("STRAVA_API_BASE", "").strip().rstrip("/") or DEFAULT_API_BASE


# ---------------- The functions the app uses ----------------

# Where to send the member to approve the connection.
# state is "<user id>.<random text>". The callback only accepts the exact one it gave out.
def get_authorization_url(state):
    if is_mock():
        # Skip Strava and come straight back, with the same things Strava would send
        user_id = state.partition(".")[0]
        return url_for("strava.callback", code=f"mock-{user_id}", state=state, scope=SCOPE)
    return AUTHORIZE_URL + "?" + urlencode({
        "client_id": os.environ["STRAVA_CLIENT_ID"],
        "redirect_uri": os.environ["STRAVA_REDIRECT_URI"],
        "response_type": "code",
        "approval_prompt": "auto",
        "scope": SCOPE,
        "state": state,
    })


# Returns what strava_connections stores, with the tokens already encrypted
def exchange_code_for_tokens(code):
    if is_mock():
        try:
            athlete_id = 9_000_000_000 + int(code.removeprefix("mock-"))
        except ValueError:
            raise StravaAccessError("Not a mock code") from None
        reply = mock_tokens(athlete_id)
    else:
        reply = call("POST", TOKEN_URL, data={**app_keys(), "code": code, "grant_type": "authorization_code"}).json()
        athlete_id = reply["athlete"]["id"]
    return {"strava_athlete_id": athlete_id, "strava_is_mock": is_mock(), **token_fields(reply)}


def needs_refresh(connection):
    return connection["strava_token_expires_at"] < datetime.now(timezone.utc) + timedelta(minutes=5)


# Strava replaces the refresh token too, so save everything this returns straight away
def refresh_access_token(connection):
    if is_mock():
        return token_fields(mock_tokens(connection["strava_athlete_id"]))
    refresh_token = decrypt_token(connection["strava_refresh_token"])
    return token_fields(call("POST", TOKEN_URL, data={
        **app_keys(), "refresh_token": refresh_token, "grant_type": "refresh_token",
    }).json())


# Tells Strava to forget the connection. The caller deletes our copy.
def deauthorize(connection):
    if is_mock():
        return
    keys = app_keys()
    call(
        "POST", REVOKE_URL,
        auth=(keys["client_id"], keys["client_secret"]),
        data={"token": decrypt_token(connection["strava_access_token"])},
    )


# Newest activities after a moment (a datetime), ready for the strava_activities table
def fetch_recent_activities(connection, after_timestamp=None):
    if is_mock():
        raw = [a for a in mock_activities(connection["user_id"])
               if after_timestamp is None or datetime.fromisoformat(a["start_date"]) >= after_timestamp]
    else:
        params = {"per_page": 100}
        if after_timestamp:
            params["after"] = int(after_timestamp.timestamp())
        raw = call(
            "GET", api_base() + "/athlete/activities", params=params,
            headers={"Authorization": f"Bearer {decrypt_token(connection['strava_access_token'])}"},
        ).json()
    return [{
        "external_activity_id": str(a["id"]),
        "name": a.get("name") or "Run",
        "sport_type": a.get("sport_type") or a.get("type") or "Unknown",
        "distance_m": a.get("distance") or 0,
        "moving_time_s": a.get("moving_time") or 0,
        "elapsed_time_s": a.get("elapsed_time") or 0,
        "start_date": datetime.fromisoformat(a["start_date"]),
        "is_mock": is_mock(),
        "raw_payload": {field: a[field] for field in KEPT_FIELDS if field in a},
    } for a in raw]


# Is this activity that check-in? Both are rows from the database.
# It must be a run that started around check-in, with a similar distance.
def match_activity_to_checkin(activity, checkin):
    start, distance = checkin["check_in_time"], checkin["distance"]
    if start is None or distance is None or activity["sport_type"] not in RUN_TYPES:
        return False
    if not start - timedelta(minutes=30) <= activity["start_date"] <= start + timedelta(hours=3):
        return False
    # The club counts whole km, so allow half a km either way, or 15% if that is more
    return abs(activity["distance_m"] - distance * 1000) <= max(500, distance * 150)


# ---------------- Made-up data for mock mode ----------------

def mock_tokens(athlete_id):
    expires = datetime.now(timezone.utc) + timedelta(hours=6)
    return {
        "access_token": f"mock-access-{athlete_id}",
        "refresh_token": f"mock-refresh-{athlete_id}",
        "expires_at": expires.timestamp(),
    }


# One activity for each of the member's own recent check-ins, plus a long solo run that must not match.
# IDs and numbers are always the same for the same check-in, so syncing twice adds nothing.
def mock_activities(user_id):
    runs = []
    for checkin in [c for c in db.load_checkins(user_id) if c["check_in_time"] and c["distance"]][:10]:
        metres = checkin["distance"] * 1000 + checkin["id"] * 37 % 90 - 30
        seconds = int(metres * 0.38) + checkin["id"] % 40
        runs.append((f"mock-{user_id}-{checkin['run_date']}", "Club run", metres, seconds,
                     checkin["check_in_time"] + timedelta(minutes=4)))
    morning = datetime.now(db.CLUB_TZ).replace(hour=6, minute=30, second=0, microsecond=0) - timedelta(days=2)
    runs.append((f"mock-{user_id}-solo", "Morning long run", 8240, 3110, morning))
    return [{
        "id": activity_id,
        "name": name,
        "type": "Run",
        "sport_type": "Run",
        "distance": float(metres),
        "moving_time": seconds,
        "elapsed_time": seconds + 45,
        "start_date": start.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
        "start_date_local": start.astimezone(db.CLUB_TZ).replace(tzinfo=None).isoformat() + "Z",
        "average_speed": round(metres / seconds, 3),
        "manual": False,
        "trainer": False,
    } for activity_id, name, metres, seconds, start in runs]
