# Connect, sync and disconnect Strava. A match only shows a badge:
# nothing here adds km, changes a run's status or skips the organiser's review.
import hmac
import os
import secrets
from datetime import timedelta
from functools import wraps

from flask import Blueprint, abort, current_app, flash, redirect, request, session, url_for

import db
from auth import current_user, profile_required
from club import now
from services import strava_service

bp = Blueprint("strava", __name__, url_prefix="/integrations/strava")

SYNC_DAYS = 30


# While Strava is made up, only admins see it on the live site. On a laptop everyone does.
def strava_visible():
    user = current_user()
    if user is None:
        return False
    return not (strava_service.is_mock() and os.environ.get("VERCEL")) or user["role"] == "admin"


def strava_required(view):
    @wraps(view)
    @profile_required
    def wrapper(*args, **kwargs):
        if not strava_visible():
            abort(404)
        return view(*args, **kwargs)
    return wrapper


# The member's connection, or None. One made in the other mode doesn't count, so mock data never shows as real.
def current_connection():
    connection = db.get_strava_connection(current_user()["id"])
    if connection and connection["strava_is_mock"] == strava_service.is_mock():
        return connection
    return None


def back(message, category="message"):
    flash(message, "strava-" + category)  # shown inside the Strava card, see _flashes.html
    return redirect(url_for("profile.profile", _anchor="strava"))


@bp.route("/connect", methods=["POST"])
@strava_required
def connect():
    state = f"{current_user()['id']}.{secrets.token_urlsafe(24)}"
    session["strava_state"] = state
    return redirect(strava_service.get_authorization_url(state))


@bp.route("/callback")
@strava_required
def callback():
    expected = session.pop("strava_state", "")
    if not expected or not hmac.compare_digest(expected.encode(), request.args.get("state", "").encode()):
        return back("That Strava link has expired. Please try again.", "error")
    if request.args.get("error"):
        return back("Strava wasn't connected, because access was refused.", "error")
    scope = request.args.get("scope", "")
    if "activity:read" not in scope.split(","):
        return back("Strava needs permission to view your activities. Connect again and leave that box ticked.", "error")
    try:
        tokens = strava_service.exchange_code_for_tokens(request.args.get("code", ""))
        db.save_strava_connection(current_user()["id"], {**tokens, "strava_scope": scope})
    except strava_service.StravaError as error:
        current_app.logger.warning("Strava connect failed: %s", error)
        return back("Strava couldn't be connected. Please try again.", "error")
    except db.AlreadyTaken:
        return back("That Strava account is already connected to another member.", "error")
    return back("Strava is connected. Sync to load your runs.")


@bp.route("/sync", methods=["POST"])
@strava_required
def sync():
    user_id, connection = current_user()["id"], current_connection()
    if connection is None or not connection["strava_connected"]:
        return back("Connect Strava first.", "error")
    try:
        if strava_service.needs_refresh(connection):
            tokens = strava_service.refresh_access_token(connection)
            db.save_strava_tokens(user_id, tokens)
            connection = {**connection, **tokens}
        activities = strava_service.fetch_recent_activities(connection, now() - timedelta(days=SYNC_DAYS))
    except strava_service.StravaAccessError as error:
        current_app.logger.warning("Strava sync refused: %s", error)
        db.mark_strava_disconnected(user_id)
        return back("Strava no longer accepts this connection. Please connect again.", "error")
    except strava_service.StravaError as error:
        current_app.logger.warning("Strava sync failed: %s", error)
        return back("Strava isn't answering right now. Try again later.", "error")

    with db.transaction():
        db.save_strava_activities(user_id, activities)
        matches = find_matches(db.load_strava_activities(user_id, strava_service.is_mock()), db.load_checkins(user_id))
        db.save_strava_matches(user_id, matches)
        db.set_strava_synced(user_id)
    count = len(matches)
    return back(f"Synced. {count} {'activity matches' if count == 1 else 'activities match'} your check-ins.")


# Each check-in gets the closest activity by distance, and each activity is used once.
# Returns {activity id: check-in id}
def find_matches(activities, checkins):
    matches = {}
    for checkin in checkins:
        if checkin["status"] == "rejected":
            continue
        fits = [a for a in activities
                if a["id"] not in matches and strava_service.match_activity_to_checkin(a, checkin)]
        if fits:
            closest = min(fits, key=lambda a: abs(a["distance_m"] - checkin["distance"] * 1000))
            matches[closest["id"]] = checkin["id"]
    return matches


@bp.route("/disconnect", methods=["POST"])
@strava_required
def disconnect():
    connection = current_connection()
    if connection is None:
        return back("Strava isn't connected.", "error")
    try:
        strava_service.deauthorize(connection)
    except strava_service.StravaError as error:
        # Our copy is deleted anyway. The member can also remove the app in Strava's own settings.
        current_app.logger.warning("Strava deauthorize failed: %s", error)
    db.delete_strava(current_user()["id"])
    return back("Strava is disconnected, and its activities were deleted here.")
