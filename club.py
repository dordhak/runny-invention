# Small helpers shared by app.py, auth.py, member_profile.py and strava_routes.py.
# They live here because those files can't import app.py: app.py imports them.
import os
from datetime import datetime

import db

PACE_GROUPS = ["Fast", "Medium", "Slow"]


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
