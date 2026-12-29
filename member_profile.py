# Onboarding, the profile page, a member's own runs, and uploaded photos.
import re
from datetime import timedelta

from flask import Blueprint, Response, abort, flash, redirect, render_template, request, session, url_for

import db
import schedule
from auth import current_user, login_required, next_url, profile_required
from club import PACE_GROUPS, clean_tp_id, current_streak, now
from services import avatar_storage, strava_service
from strava_routes import current_connection, strava_visible

bp = Blueprint("profile", __name__)


# ---------------- Checking the form ----------------

# Returns a whole number, or None if the box was left empty
def read_number(value, low, high, message):
    value = value.strip()
    if not value:
        return None
    if not (value.isascii() and value.isdigit() and low <= int(value) <= high):
        raise ValueError(message)
    return int(value)


def read_phone(value):
    value = " ".join(value.split())
    if value and not (re.fullmatch(r"\+?[0-9][0-9 ()-]*", value) and 7 <= len(re.sub(r"[^0-9]", "", value)) <= 15):
        raise ValueError("Enter a phone number with 7 to 15 digits, for example +60 12 345 6789.")
    return value or None


# Used by onboarding and the profile page.
# Returns (profile, photo, errors). errors is {field name: message}, empty when everything is fine.
def read_profile(form, files, user):
    profile, errors, photo = {}, {}, None

    def field(name, read):
        try:
            profile[name] = read(form.get(name, ""))
        except ValueError as error:
            errors[name] = str(error)

    def read_tp_id(value):
        tp_id = clean_tp_id(value)
        if not re.fullmatch(r"tp[0-9]{6}", tp_id):
            raise ValueError("Enter TP and 6 digits, for example TP123456.")
        return tp_id

    def read_name(value):
        name = " ".join(value.split())
        if not name or not name.isprintable():
            raise ValueError("Enter the name you want other runners to see.")
        if len(name) > 60:
            raise ValueError("Use 60 characters or fewer.")
        # The name is on public pages, and TP numbers must never be
        if re.search(r"tp\s*[0-9]{4,}", name, re.IGNORECASE):
            raise ValueError("Leave your TP number out of your name, because everyone can see it.")
        return name

    def read_pace(value):
        if value not in PACE_GROUPS:
            raise ValueError("Choose a pace group.")
        return value

    def read_contact_name(value):
        name = " ".join(value.split())
        if len(name) > 60 or not name.isprintable():
            raise ValueError("Use 60 characters or fewer.")
        return name or None

    if user["has_checked_in"]:
        profile["tp_id"] = user["tp_id"]  # locked after the first check-in
    else:
        field("tp_id", read_tp_id)
    field("display_name", read_name)
    field("default_pace_group", read_pace)
    field("preferred_distance_km", lambda v: read_number(v, 1, 5, "Choose from 1 to 5 km."))
    field("weekly_goal_km", lambda v: read_number(v, 1, 200, "Enter a whole number from 1 to 200."))
    field("phone", read_phone)
    field("emergency_contact_name", read_contact_name)
    field("emergency_contact_phone", read_phone)
    # One without the other is no use in an emergency
    if "emergency_contact_name" not in errors and "emergency_contact_phone" not in errors:
        if profile["emergency_contact_name"] and not profile["emergency_contact_phone"]:
            errors["emergency_contact_phone"] = "Add their phone number too."
        elif profile["emergency_contact_phone"] and not profile["emergency_contact_name"]:
            errors["emergency_contact_name"] = "Add their name too."

    upload = files.get("avatar")
    if upload and upload.filename:
        try:
            photo = avatar_storage.prepare_photo(upload)
        except ValueError as error:
            errors["avatar"] = str(error)
    return profile, photo, errors


# Saves the form. Returns the errors, empty when it was saved.
def save_form(user):
    profile, photo, errors = read_profile(request.form, request.files, user)
    if errors:
        return errors
    old_photo = user["custom_avatar_path"]
    keep_old = photo is None and not request.form.get("remove_avatar")
    try:
        # Everything is saved together, or nothing is
        with db.transaction():
            profile["custom_avatar_path"] = avatar_storage.save(photo) if photo else (old_photo if keep_old else None)
            db.save_profile(user["id"], profile)
            if old_photo and not keep_old:
                avatar_storage.delete(old_photo)
    except db.AlreadyTaken:
        return {"tp_id": "That TP number is already registered. Check it, or ask an admin for help."}
    return {}


# What the form shows: what was just typed after an error, otherwise what is saved
def form_values(user):
    if request.method == "POST":
        values = request.form.to_dict()
        if user["has_checked_in"]:
            values["tp_id"] = user["tp_id"].upper()
        return values
    return {**user, "tp_id": (user["tp_id"] or "").upper()}


# ---------------- Pages ----------------

@bp.route("/onboarding", methods=["GET", "POST"])
@login_required
def onboarding():
    user = current_user()
    if user["profile_completed"]:
        return redirect(url_for("profile.profile"))
    errors = {}
    if request.method == "POST":
        errors = save_form(user)
        if not errors:
            flash("You're all set. Welcome to the club.", "message")
            return redirect(next_url() if "next" in session else url_for("profile.profile"))
    return render_template("onboarding.html", user=user, values=form_values(user), errors=errors), 400 if errors else 200


@bp.route("/profile", methods=["GET", "POST"])
@profile_required
def profile():
    user = current_user()
    errors = {}
    if request.method == "POST":
        errors = save_form(user)
        if not errors:
            flash("Your profile is saved.", "message")
            return redirect(url_for("profile.profile"))

    connection, activities = None, []
    if strava_visible():
        saved = current_connection()
        if saved:
            # Only what the page shows, so a token can't end up on it
            connection = {
                "strava_connected": saved["strava_connected"],
                "strava_is_mock": saved["strava_is_mock"],
                "synced_at": db.to_iso(saved["strava_last_synced_at"]),
            }
            activities = [
                {**activity, "date": db.to_iso(activity["start_date"])[:10]}
                for activity in db.load_strava_activities(user["id"], strava_service.is_mock())[:8]
            ]
    return render_template(
        "profile.html",
        user=user,
        values=form_values(user),
        errors=errors,
        week_km=week_km(db.load_checkins(user["id"])),
        strava=connection,
        activities=activities,
    ), 400 if errors else 200


# Verified km since Monday
def week_km(checkins):
    today = now().date()
    monday = today - timedelta(days=today.weekday())
    return sum(c["distance"] or 0 for c in checkins if c["status"] == "verified" and c["run_date"] >= monday)


@bp.route("/my-runs")
@profile_required
def my_runs():
    user = current_user()
    checkins = db.load_checkins(user["id"])
    matched = set()
    if strava_visible() and current_connection():
        matched = {a["matched_checkin_id"] for a in db.load_strava_activities(user["id"], strava_service.is_mock())}
    runs = [{
        "date": c["run_date"].isoformat(),
        "location": c["location"],
        "status": c["status"],
        "distance": c["distance"],
        "minutes": int((c["finish_time"] - c["check_in_time"]).total_seconds() // 60)
                   if c["finish_time"] and c["check_in_time"] else None,
        "strava": c["id"] in matched,
    } for c in checkins]
    # Runs nobody came to are left out, so they can't end a streak
    held = [s["date"] for s in db.load_sessions() if schedule.was_held(s) and s["attendees"]]
    verified = {c["run_date"].isoformat() for c in checkins if c["status"] == "verified"}
    return render_template("my-runs.html", user=user, runs=runs, week_km=week_km(checkins), streak=current_streak(held, verified))


# Photos are public, because the leaderboard shows them. The random name says nothing about the owner.
@bp.route("/avatars/<key>")
def avatar(key):
    photo = avatar_storage.load(key)
    if photo is None:
        abort(404)
    data, content_type = photo
    return Response(data, mimetype=content_type, headers={
        # A new photo gets a new name, so this one can be kept forever
        "Cache-Control": "public, max-age=31536000, immutable",
        "X-Content-Type-Options": "nosniff",
    })
