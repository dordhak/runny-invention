# Google sign-in, and who may open which page.
import os
from functools import wraps

import requests
from authlib.integrations.flask_client import OAuth, OAuthError
from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, session, url_for

import db
from club import required_setting

bp = Blueprint("auth", __name__)
oauth = OAuth()

# Pages that login may send someone on to. next= holds one of these names, never an address,
# so a link can't use our login page to send people to another website.
NEXT_PAGES = {
    "checkin", "finish", "profile.profile", "profile.my_runs",
    "plan_runs", "close_group", "assign_pacer", "search_runner",
}


def init_app(app):
    app.config["GOOGLE_REDIRECT_URI"] = required_setting("GOOGLE_REDIRECT_URI")
    oauth.init_app(app)
    oauth.register(
        "google",
        client_id=required_setting("GOOGLE_CLIENT_ID"),
        client_secret=required_setting("GOOGLE_CLIENT_SECRET"),
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={"scope": "openid email profile", "timeout": 10},
        overwrite=True,
    )
    app.register_blueprint(bp)


# ADMIN_EMAILS and ALLOWED_EMAIL_DOMAINS are lists separated by commas
def setting_list(name):
    return {item.strip().lower() for item in os.environ.get(name, "").split(",") if item.strip()}


# ---------------- Who is signed in ----------------

# ADMIN_EMAILS decides who is an admin, and the pacer badge decides who is a pacer.
# The role column is a copy of the answer.
def role_for(user):
    if user["email"] in setting_list("ADMIN_EMAILS"):
        return "admin"
    return "pacer" if user["pacer"] else "runner"


# The signed-in user, or None. Checked on every request, so removing an admin works straight away.
def current_user():
    if "user" not in g:
        user_id = session.get("user_id")
        g.user = db.get_user(user_id) if user_id else None
        if g.user and g.user["role"] != role_for(g.user):
            g.user["role"] = role_for(g.user)
            db.set_role(g.user["id"], g.user["role"])
    return g.user


# Put one of these three under @app.route
def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_user() is None:
            return redirect(url_for("auth.login", next=request.endpoint))
        return view(*args, **kwargs)
    return wrapper


# Signed in, and finished with onboarding
def profile_required(view):
    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if not current_user()["profile_completed"]:
            if request.endpoint in NEXT_PAGES:
                session["next"] = request.endpoint
            return redirect(url_for("profile.onboarding"))
        return view(*args, **kwargs)
    return wrapper


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if current_user()["role"] != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapper


# ---------------- Signing in and out ----------------

# The page they were trying to open. It is used once.
def next_url():
    page = session.pop("next", None)
    return url_for(page if page in NEXT_PAGES else "home")


@bp.route("/login")
def login():
    if request.args.get("next") in NEXT_PAGES:
        session["next"] = request.args["next"]
    if current_user():
        return redirect(next_url())
    return render_template("login.html")


@bp.route("/auth/google")
def google():
    try:
        # Authlib puts a random state and nonce in the session, and checks both in the callback.
        # select_account lets people on a shared phone choose who they are.
        return oauth.google.authorize_redirect(current_app.config["GOOGLE_REDIRECT_URI"], prompt="select_account")
    except requests.RequestException:
        return login_failed("Google can't be reached right now. Try again in a minute.")


def login_failed(message):
    flash(message, "error")
    return redirect(url_for("auth.login"))


@bp.route("/auth/google/callback")
def google_callback():
    try:
        # Checks the state, then the ID token's signature, issuer, audience, expiry and nonce
        google_user = oauth.google.authorize_access_token().get("userinfo") or {}
    except OAuthError as error:
        # Only the error's name is logged. The rest could hold a code or a token.
        current_app.logger.warning("Google sign-in failed: %s", error.error)
        if error.error == "access_denied":
            return login_failed("Sign-in was cancelled.")
        return login_failed("Sign-in didn't work or took too long. Please try again.")
    except requests.RequestException:
        return login_failed("Google can't be reached right now. Try again in a minute.")

    email = (google_user.get("email") or "").strip().lower()
    if not google_user.get("sub") or not email or google_user.get("email_verified") is not True:
        return login_failed("Google hasn't verified that email address, so it can't be used here.")
    domains = setting_list("ALLOWED_EMAIL_DOMAINS")
    if domains and email.rpartition("@")[2] not in domains:
        return login_failed("Please use an account from: " + ", ".join(sorted(domains)))

    picture = google_user.get("picture") or ""
    try:
        user_id = db.save_google_login(
            google_sub=google_user["sub"],
            email=email,
            display_name=" ".join((google_user.get("name") or "").split())[:60] or "Runner",
            avatar_url=picture if picture.startswith("https://") else None,
        )
    except db.AlreadyTaken:
        # A different Google account already uses this email. Never join accounts by email.
        return login_failed("That email already belongs to another account here. Ask an admin for help.")

    page = session.get("next")
    session.clear()  # nothing from before the login is kept, except where they were going
    session["user_id"] = user_id
    session.permanent = True
    if page:
        session["next"] = page
    if not db.get_user(user_id)["profile_completed"]:
        return redirect(url_for("profile.onboarding"))
    return redirect(next_url())


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("home"))
