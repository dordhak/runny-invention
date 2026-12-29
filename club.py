# Small helpers shared by app.py, auth.py, member_profile.py, schedule.py and strava_routes.py.
# They live here because those files can't import app.py: app.py imports them.
import os
from datetime import datetime

import db

PACE_GROUPS = ["Fast", "Medium", "Slow"]
DEFAULT_GEOFENCE_M = 200


# Settings come from .env on your laptop, and from the Vercel dashboard online
def required_setting(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} is not set. See .env.example.")
    return value


# The server's clock in Malaysian time, never the phone's
def now():
    return datetime.now(db.CLUB_TZ)


def today_iso():
    return now().date().isoformat()


def clean_tp_id(value):
    return value.strip().lower().replace(" ", "")


# How many club runs in a row a member has a verified run for. All days are ISO dates.
# Today doesn't break a streak, because that run may still be waiting for approval.
def current_streak(held_days, verified_days):
    streak = 0
    for day in sorted(held_days, reverse=True):
        if day in verified_days:
            streak += 1
        elif day != today_iso():
            break
    return streak
