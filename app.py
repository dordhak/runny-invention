import math
import os
## reqest (to read from data), redirect(to send the user back to a / or sucess page after submitting )
## session is Flask's signed cookie (who is logged in), it is NOT a run club session
from flask import Flask, Response, abort, render_template, request, redirect, session, flash, url_for
from datetime import date, datetime, timedelta

from flask_wtf.csrf import CSRFError, CSRFProtect

import auth
import db
import member_profile
import schedule
import strava_routes
from auth import admin_required, current_user, profile_required
from club import DEFAULT_GEOFENCE_M, PACE_GROUPS, clean_tp_id, now, required_setting, today_iso
from db import load_runner, load_sessions, save_runner, save_session
from services import avatar_storage, strava_service

## Creates a flask application object, It creates a flask application which holds data(settings) and actions (functions/methods)
# it passes the name __name__ look for templates
app = Flask(__name__)

required_setting("DATABASE_URL")
# The key signs the login cookie so nobody can forge it
app.secret_key = required_setting("FLASK_SECRET_KEY")
# Lax stops other websites from submitting our forms with the member's cookie
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=30)
# Every POST form needs a csrf_token. It lasts as long as the login: the usual one hour
# would make "I'm finished" fail after a long run.
app.config["WTF_CSRF_TIME_LIMIT"] = None
# The largest photo, plus a little room for the rest of the form
app.config["MAX_CONTENT_LENGTH"] = avatar_storage.MAX_BYTES + 100_000
# Vercel sets VERCEL. There the cookie is only sent over HTTPS, which localhost doesn't have.
app.config["SESSION_COOKIE_SECURE"] = bool(os.environ.get("VERCEL"))
app.teardown_appcontext(db.close_connection)

CSRFProtect(app)
strava_service.check_settings(app.logger)
auth.init_app(app)
app.register_blueprint(member_profile.bp)
app.register_blueprint(strava_routes.bp)


# Every template can use these. The header needs to know who is signed in.
@app.context_processor
def shared_values():
    return {"current_user": current_user(), "strava_visible": strava_routes.strava_visible(), "strava_mock": strava_service.is_mock()}

MIN_MINUTES_PER_KM = 3

# What each flag on a run means, shown to the runner and the pacer
FLAG_LABELS = {
    "no_gps": "No GPS location",
    "outside_geofence": "Outside the venue area",
    "venue_not_set": "Venue location not set",
    "too_fast": "Finished too quickly",
}

# A decorator that maps the URL to a function right below it.
## The "/" means the homepage
## when someone vists that URL, FLask will automatically run home()
@app.route("/")
def home():
    sessions = load_sessions()
    club_session = find_session(sessions, today_iso())
    session_open = schedule.checkin_open(club_session)
    upcoming = schedule.coming_up(sessions)
    # Both pages show the next run
    next_runs = {
        "session_open": session_open,
        "venue": (club_session or {}).get("location"),
        "upcoming": upcoming[:3],
        "next_run": next((run for run in upcoming if not run["cancelled"]), None),
        "today_label": f"{now():%A} {now().day} {now():%B}",
    }
    # Visitors see the photos and the Google button. Signing in brings them back here, to the home page.
    if current_user() is None:
        return render_template("landing.html", totals=schedule.club_totals(sessions), **next_runs)

    runners = load_runner()
    return render_template(
        "index.html",
        total_runners=len(runners),
        # Only the numbers go to the page, never names or TP numbers
        pace_counts={pace: len(group) for pace, group in todays_groups(runners).items()},
        step=next_step(runners, session_open),
        **next_runs,
    )

# What the main button on the home page should do for this member
def next_step(runners, session_open):
    if not current_user()["profile_completed"]:
        return "profile"
    runner, day = current_run(runners)
    if runner is not None:
        return "finish" if can_finish(runner, day) else "done"
    return "check_in" if session_open else "wait"

# ---------------- Helpers for run validation ----------------

def find_runner(runners, tp_id):
    for runner in runners:
        if clean_tp_id(runner["tp_id"]) == tp_id:
            return runner
    return None

def find_session(sessions, day):
    for club_session in sessions:
        if club_session.get("date") == day:
            return club_session
    return None

def get_run(runner, day):
    return (runner.get("runs") or {}).get(day)

# A date with no run record was checked in before validation existed (or through main.py).
# Its km were already added, so it counts as verified.
def run_status(runner, day):
    run = get_run(runner, day)
    if run is not None:
        return run.get("status", "pending")
    if day in runner.get("dates", []):
        return "verified"
    return None

def can_finish(runner, day):
    run = get_run(runner, day) or {}
    return run_status(runner, day) in ("pending", "pending_review") and not run.get("finish_time")

def total_km(runner):
    return runner.get("total_km", runner.get("distance", 0))

# Anything that isn't Fast or Medium goes to Slow, same as main.py
def pace_of(runner):
    pace = runner.get("pace_choice")
    return pace if pace in ("Fast", "Medium") else "Slow"

# Who is in each pace group today. Used by the home page and /pace-groups, so they always agree
def todays_groups(runners):
    today = today_iso()
    groups = {"Fast": [], "Medium": [], "Slow": []}

    for r in runners:
        status = run_status(r, today)
        # Rejected runs are left out, both pages are public
        if status is not None and status != "rejected":
            # Only pass what the page shows, so a tp_id can't end up on it
            groups[pace_of(r)].append({"name": r["name"], "pacer": r.get("pacer", False), "status": status})
    return groups

def parse_distance(value):
    try:
        distance = int(value)
    except (TypeError, ValueError):
        return None
    return distance if 1 <= distance <= 5 else None

# Returns (lat, lng), or None if either is missing or makes no sense
def parse_location(form):
    try:
        lat = float(form.get("lat", ""))
        lng = float(form.get("lng", ""))
    except ValueError:
        return None
    # this comparison is also False for NaN
    if -90 <= lat <= 90 and -180 <= lng <= 180:
        return lat, lng
    return None

# Haversine formula: distance in metres between two points on the globe
def haversine_m(lat1, lng1, lat2, lng2):
    lat1, lng1, lat2, lng2 = map(math.radians, (lat1, lng1, lat2, lng2))
    a = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2)
    return 2 * 6371000 * math.asin(math.sqrt(min(1, a)))

# Returns (metres from the venue, flag). The flag is None when the runner is at the venue.
def check_location(club_session, location):
    club_session = club_session or {}
    lat, lng = club_session.get("lat"), club_session.get("lng")
    if lat is None or lng is None:
        return None, "venue_not_set"
    if location is None:
        return None, "no_gps"
    metres = haversine_m(lat, lng, *location)
    if metres > (club_session.get("geofence_m") or DEFAULT_GEOFENCE_M):
        return round(metres), "outside_geofence"
    return round(metres), None

def elapsed_seconds(run, end):
    try:
        start = datetime.fromisoformat(run["check_in_time"])
        return int((end - start).total_seconds())
    except (KeyError, TypeError, ValueError):
        return None

def add_flag(run, flag):
    flags = run.setdefault("flags", [])
    if flag and flag not in flags:
        flags.append(flag)

# The ONLY place that adds km. Does nothing if the run was already counted.
def credit_run(runner, run, verified_by):
    if run.get("status") == "verified":
        return False
    distance = run.get("distance", runner.get("distance", 0))
    runner["total_km"] = runner.get("total_km", 0) + distance
    runner["session"] = runner.get("session", 0) + 1
    runner["distance"] = distance
    run["status"] = "verified"
    run["verified_time"] = now().isoformat(timespec="seconds")
    run["verified_by"] = verified_by
    return True

@app.route("/checkin",methods = ["GET", "POST"] )
@profile_required
def checkin():
    today = today_iso()
    user = current_user()

    def show_page(error=None, code=200, already_in=False):
        club_session = find_session(load_sessions(), today)
        session_open = schedule.checkin_open(club_session)
        closed = None if session_open else schedule.closed_reason(club_session)
        return render_template("checkin.html", error=error, session_open=session_open, closed=closed, already_in=already_in, user=user), code

    if request.method == "GET":
        already_in = run_status(find_runner(load_runner(), user["tp_id"]), today) is not None
        return show_page(already_in=already_in)

    pace_choice = request.form.get("pace_choice")
    if pace_choice not in PACE_GROUPS:
        return show_page("Please choose a pace group!!", 400)
    distance = parse_distance(request.form.get("distance"))
    if distance is None:
        return show_page("Please enter a whole number of km from 1 to 5!!", 400)
    location = parse_location(request.form)

    with db.transaction():
        sessions = load_sessions()
        club_session = find_session(sessions, today)
        if not schedule.checkin_open(club_session):
            return show_page(". ".join(schedule.closed_reason(club_session)), 400)

        runners = load_runner()
        # Onboarding created this runner, so it always exists
        runner = find_runner(runners, user["tp_id"])
        if run_status(runner, today) is not None:
            return show_page(f"You've already checked in today, {runner['name']}", already_in=True)

        # Old records may have no total_km. Save it before distance changes, because it falls back to distance.
        runner["total_km"] = total_km(runner)
        runner["pace_choice"] = pace_choice
        runner["distance"] = distance
        runner.setdefault("dates", []).append(today)

        metres, flag = check_location(club_session, location)
        run = {
            "status": "pending_review" if flag else "pending",
            "distance": distance,
            "check_in_time": now().isoformat(timespec="seconds"),
            "check_in_m": metres,
            "finish_time": None,
            "finish_m": None,
            "flags": [],
            "verified_time": None,
            "verified_by": None,
        }
        add_flag(run, flag)
        if not runner.get("runs"):
            runner["runs"] = {}
        runner["runs"][today] = run

        # This also adds them to today's attendance
        save_runner(runners)

    # Shown once on the next page, then removed by show_finish(). Never put the tp_id in here.
    session["just_checked_in"] = {
        "name": runner["name"][:80],  # the cookie has a size limit
        "pace": pace_choice,
        "pacer": bool(runner.get("pacer", False)),
        # credit_run() adds this session to the total once the run is verified
        "session_count": runner.get("session", 0) + 1,
    }
    return redirect("/finish")


# Works out which run the signed-in member is finishing. Returns (runner, day) or (None, None)
def current_run(runners):
    runner = find_runner(runners, current_user()["tp_id"])
    if runner is None:
        return None, None
    if run_status(runner, today_iso()) is not None:
        return runner, today_iso()
    # A run that crosses midnight can still be finished, older ones can't
    yesterday = (now().date() - timedelta(days=1)).isoformat()
    run = get_run(runner, yesterday)
    if run and not run.get("finish_time") and run.get("status") in ("pending", "pending_review"):
        return runner, yesterday
    return None, None


@app.route("/finish", methods=["GET", "POST"])
@profile_required
def finish():
    if request.method == "GET":
        return show_finish()

    distance = parse_distance(request.form.get("distance"))
    if distance is None:
        return show_finish("Please enter a whole number of km from 1 to 5!!", 400)
    location = parse_location(request.form)

    with db.transaction():
        runners = load_runner()
        runner, day = current_run(runners)
        if runner is None:
            return show_finish("No open run found. Check in first!", 400)
        run = get_run(runner, day)
        # The first finish is final. A second tap, or a run a pacer already closed, changes nothing.
        if run is None or run.get("finish_time") or run.get("status") not in ("pending", "pending_review"):
            return redirect("/finish")

        finished_at = now()
        run["distance"] = distance
        run["finish_time"] = finished_at.isoformat(timespec="seconds")
        run["finish_m"], flag = check_location(find_session(load_sessions(), day), location)
        add_flag(run, flag)
        elapsed = elapsed_seconds(run, finished_at)
        if elapsed is None or elapsed < distance * MIN_MINUTES_PER_KM * 60:
            add_flag(run, "too_fast")

        # A flag from check-in is still in the list, so that run waits for an organiser too
        if run["flags"]:
            run["status"] = "pending_review"
        else:
            credit_run(runner, run, "gps")
        save_runner(runners)
    return redirect("/finish")


def show_finish(error=None, code=200):
    # pop() means a refresh finds nothing. no-store stops the Back button from replaying a saved copy.
    just_checked_in = session.pop("just_checked_in", None)
    headers = {"Cache-Control": "no-store"} if just_checked_in else {}
    runner, day = current_run(load_runner())
    if runner is None:
        return render_template("finish.html", error=error, runner_name=None), code, headers
    run = get_run(runner, day) or {}
    status = run_status(runner, day)
    end = now()
    if run.get("finish_time"):
        end = datetime.fromisoformat(run["finish_time"])
    return render_template(
        "finish.html",
        error=error,
        runner_name=runner["name"],
        status=status,
        distance=run.get("distance", runner.get("distance", 0)),
        elapsed=elapsed_seconds(run, end),
        finished=bool(run.get("finish_time")),
        can_finish=can_finish(runner, day),
        reasons=[FLAG_LABELS.get(f, f) for f in run.get("flags", [])],
        total_km=total_km(runner),
        just_checked_in=just_checked_in,
    ), code, headers

# Adding in the leaderboard route to app.py 
# @app.route("/leadeboard", methods=["GET"])
# def show_leader(): //the method GET is alwys set by deafult 
@app.route("/leaderboard",methods=["GET"])
def show_leader():
    runners = load_runner()
    if len(runners) == 0:
        print("Nobody has shown up yet!!")
    period = "all" if request.args.get("period") == "all" else "month"
    board = []
    for r in runners:
        entry = public_runner(r)
        if period == "month":
            entry["total_km"], entry["session"] = month_total(r, today_iso()[:7])
        # Runners with 0 km have no verified run yet
        if entry["total_km"] > 0:
            board.append(entry)
    board.sort(key=lambda entry: entry["total_km"], reverse=True)
    return render_template("leaderboard.html", runners=board, period=period, month_name=f"{now():%B}")

# Verified km and number of runs in one month, given as YYYY-MM.
# Dates from before run validation have no distance of their own, so they only count towards all time.
def month_total(runner, month):
    verified = [run for day, run in (runner.get("runs") or {}).items() if day.startswith(month) and run.get("status") == "verified"]
    return sum(run.get("distance") or 0 for run in verified), len(verified)

# Everything the public may see about a runner. Never add the TP number, email, phone or emergency contact.
def public_runner(runner):
    return {
        "name": runner["name"],
        "pace": pace_of(runner),
        "total_km": total_km(runner),
        "session": runner.get("session", 0),
        "pacer": runner.get("pacer", False),
        "avatar_url": runner.get("avatar_url"),
        "custom_avatar_path": runner.get("custom_avatar_path"),
    }

# 
@app.route("/pace-groups",methods=["GET"])
def pace_group():
    runners = load_runner()
    today = today_iso()
    groups = todays_groups(runners)

    total = sum(len(group) for group in groups.values())
    return render_template("pace-groups.html",total=total, today=today, fast=groups["Fast"], medium=groups["Medium"],slow=groups["Slow"])


@app.route("/sessions", methods=["GET"])
def show_sessions():   # <-- rename this from load_sessions to show_sessions
    # Newest session first. Only the page is sorted, the file keeps its order
    all_sessions = load_sessions()
    sessions = sorted([s for s in all_sessions if schedule.was_held(s)], key=lambda s: (s.get("date", ""), s.get("session_number", 0)), reverse=True)
    runners = load_runner()
    runner_names = {
        r["tp_id"].strip().lower().replace(" ", ""): r["name"]
        for r in runners
    }
    return render_template(
        "sessions.html",
        sessions=sessions,
        runner_names=runner_names,
        upcoming=schedule.coming_up([s for s in all_sessions if not schedule.was_held(s)]),
    )

# The "Add to calendar" link of a planned run
@app.route("/calendar/<day>.ics")
def calendar_file(day):
    club_session = find_session(load_sessions(), day)
    text = schedule.calendar_text(club_session) if club_session else None
    if text is None:
        abort(404)
    return Response(text, mimetype="text/calendar", headers={"Content-Disposition": f'attachment; filename="run-{day}.ics"'})

# ---------------- Admin pages ----------------

@app.route("/plan-runs", methods=["GET", "POST"])
@admin_required
def plan_runs():
    error = None
    if request.method == "POST":
        action = request.form.get("action")
        if action in ("cancel", "restore"):
            message, error = schedule.set_cancelled(request.form.get("date", ""), action == "cancel")
        else:
            message, error = schedule.plan_runs(request.form)
        if not error or action in ("cancel", "restore"):
            flash(error or message, "error" if error else "message")
            return redirect(url_for("plan_runs"))

    # After a mistake in the form, show it again with what was typed
    sessions = load_sessions()
    return render_template(
        "plan-runs.html",
        error=error,
        form_values=request.form if error else schedule.suggested_plan(sessions),
        upcoming=schedule.coming_up(sessions),
        venues=sorted({s["location"] for s in sessions}),
        repeat_weeks=schedule.REPEAT_WEEKS,
        today=today_iso(),
    ), 400 if error else 200


@app.route("/assign-pacer", methods=["GET", "POST"])
@admin_required
def assign_pacer():
    error = None
    message = None

    with db.transaction():
        runners = load_runner()
        if request.method == "POST":
            runner = find_runner(runners, clean_tp_id(request.form.get("tp_id", "")))
            if runner is None:
                error = "Runner ID not found!!! Register First!"
            else:
                runner["pacer"] = not runner.get("pacer", False)
                save_runner(runners)
                db.sync_pacer_role(runner["tp_id"])
                if runner["pacer"]:
                    message = f"{runner['name']} is now assigned as a pacer."
                else:
                    message = f"{runner['name']} has been removed as a pacer."

    return render_template("assign-pacer.html", runners=runners, error=error, message=message)


@app.route("/search", methods=["GET", "POST"])
@admin_required
def search_runner():
    error = None
    matches = []
    query = ""

    if request.method == "POST":
        query = request.form.get("query", "").strip()
        normalized_query = query.lower().replace(" ", "")
        if normalized_query:
            matches = [
                runner for runner in load_runner()
                if normalized_query in runner["name"].lower().replace(" ", "")
                or normalized_query in clean_tp_id(runner["tp_id"])
            ]
            if not matches:
                error = "Runner not found"

    # Emails, phones and emergency contacts are only ever loaded here
    private = db.load_private_details() if matches else {}
    return render_template("search.html", error=error, matches=matches, query=query, private=private)


# Opens today's session, or edits it if it is already open. Returns an error message or None
def save_todays_session(form):
    location_name = form.get("location", "").strip()
    if not location_name:
        return "Location cannot be empty!!!"
    try:
        number = int(form.get("session_number", ""))
        geofence_m = int(form.get("geofence_m") or DEFAULT_GEOFENCE_M)
    except ValueError:
        return "Session number and geofence must be whole numbers!!!"
    if number <= 0:
        return "Session number must be greater than 0!!!"
    if not 20 <= geofence_m <= 5000:
        return "Geofence must be between 20 and 5000 metres!!!"
    try:
        start_time = schedule.read_time(form.get("start_time", ""))
    except ValueError:
        return "Start time is not valid!!!"
    venue = parse_location(form)
    if venue is None and (form.get("lat", "").strip() or form.get("lng", "").strip()):
        return "Latitude and longitude are not valid. Fill in both, or leave both empty."

    today = today_iso()
    with db.transaction():
        sessions = load_sessions()
        if any(s.get("session_number") == number and s.get("date") != today for s in sessions):
            return f"Session number {number} already exists, try another one!!"
        club_session = find_session(sessions, today)
        if club_session is None:
            club_session = {"session_number": number, "date": today, "location": location_name, "attendees": []}
        club_session["session_number"] = number
        club_session["location"] = location_name
        club_session["lat"], club_session["lng"] = venue or (None, None)
        club_session["geofence_m"] = geofence_m
        club_session["start_time"] = start_time
        club_session["cancelled"] = False
        save_session(club_session)
        schedule.share_venue(sessions, club_session)
    return None


# Batch close for one pace group, plus approve and reject. Returns (message, error)
def close_runs(form, day):
    action = form.get("action")
    with db.transaction():
        runners = load_runner()

        if action == "complete_group":
            pace = form.get("pace")
            if pace not in PACE_GROUPS:
                return None, "Pace group not found!!"
            # Flagged runs are skipped on purpose, each one needs its own Approve or Reject
            count = 0
            for runner in runners:
                if pace_of(runner) == pace and run_status(runner, day) == "pending":
                    credit_run(runner, get_run(runner, day), "admin")
                    count += 1
            if count:
                save_runner(runners)
            return f"{pace} group: {count} verified.", None

        runner = find_runner(runners, clean_tp_id(form.get("tp_id", "")))
        run = get_run(runner, day) if runner else None
        if run is None:
            return None, "Run not found!!"
        status = run_status(runner, day)
        if action == "approve" and status in ("pending_review", "rejected"):
            credit_run(runner, run, "admin")
            message = f"{runner['name']} approved."
        elif action == "reject" and status in ("pending", "pending_review"):
            run["status"] = "rejected"
            message = f"{runner['name']} rejected. No km added."
        else:
            return None, "That run has already been updated."
        save_runner(runners)
        return message, None


@app.route("/close-group", methods=["GET", "POST"])
@admin_required
def close_group():
    today = today_iso()
    day = request.values.get("date", today)
    try:
        day = date.fromisoformat(day).isoformat()
    except ValueError:
        day = today

    if request.method == "POST":
        if request.form.get("action") == "save_session":
            error = save_todays_session(request.form)
            message = None
            if not error:
                club_session = find_session(load_sessions(), today)
                opened = "is open" if schedule.checkin_open(club_session) else f"opens at {schedule.describe(club_session)['opens']}"
                message = f"Today's session is saved. Check-in {opened}."
        else:
            message, error = close_runs(request.form, day)
        flash(error or message, "error" if error else "message")
        # Redirect after a POST, so refreshing the page doesn't send the form again
        return redirect(url_for("close_group", date=day))

    runners = load_runner()
    sessions = load_sessions()
    groups = {pace: [] for pace in PACE_GROUPS}
    open_dates = set()
    for runner in runners:
        for run_day in (runner.get("runs") or {}):
            if run_day != day and run_status(runner, run_day) in ("pending", "pending_review"):
                open_dates.add(run_day)
        status = run_status(runner, day)
        if status is None:
            continue
        run = get_run(runner, day) or {}
        end = datetime.fromisoformat(run["finish_time"]) if run.get("finish_time") else None
        seconds = elapsed_seconds(run, end) if end else None
        groups[pace_of(runner)].append({
            "tp_id": runner["tp_id"],
            "name": runner["name"],
            "pacer": runner.get("pacer", False),
            "status": status,
            "distance": run.get("distance", runner.get("distance", 0)),
            "minutes": None if seconds is None else seconds // 60,
            "still_out": can_finish(runner, day),
            "reasons": [FLAG_LABELS.get(f, f) for f in run.get("flags", [])],
        })

    # Fill the form from today's session, or suggest the next number and the last venue
    club_session = find_session(sessions, today)
    form_values = club_session
    if form_values is None:
        past = [s for s in sessions if s["date"] < today]
        last = (past or sessions or [{}])[-1]
        numbers = [s.get("session_number", 0) for s in sessions]
        # No start time, so saving the form opens check-in straight away
        form_values = {**last, "session_number": max(numbers, default=0) + 1, "start_time": None}
    return render_template(
        "close-group.html",
        day=day,
        today=today,
        groups=groups,
        open_dates=sorted(open_dates),
        session_open=schedule.checkin_open(club_session),
        today_run=schedule.describe(club_session) if club_session else None,
        form_values=form_values,
        default_geofence=DEFAULT_GEOFENCE_M,
    )

# ---------------- Error pages ----------------

@app.errorhandler(403)
def not_allowed(error):
    return render_template("error.html", title="Admins only", text="Your account can't open this page. If you should be an admin, ask whoever runs the site to add your email."), 403


@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", title="Page not found", text="That page doesn't exist, or it has moved."), 404


@app.errorhandler(413)
def too_large(error):
    return render_template("error.html", title="That photo is too big", text="Choose a photo under 4 MB. Nothing was saved, so go back and try again."), 413


@app.errorhandler(CSRFError)
def form_expired(error):
    return render_template("error.html", title="That page was out of date", text="Nothing was saved. Go back, refresh the page and try again."), 400


if __name__ == "__main__":
    app.run(debug=True)
