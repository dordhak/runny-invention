"""Tests for sign-in, profiles, check-in and Strava.

They need an empty Postgres database on this computer, with "test" in its name. Its tables are deleted and rebuilt.

    $env:TEST_DATABASE_URL = "postgresql://postgres@127.0.0.1:5432/runclub_test"
    venv\\Scripts\\python.exe -m unittest
"""
import io
import os
import re
import threading
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlparse

import psycopg
from psycopg.conninfo import conninfo_to_dict

URL = os.environ.get("TEST_DATABASE_URL", "")
target = conninfo_to_dict(URL) if URL else {}
# These tests delete everything, so they must never reach the club's real database
if target.get("host") not in ("127.0.0.1", "localhost") or "test" not in target.get("dbname", ""):
    raise SystemExit('Set TEST_DATABASE_URL to a database on this computer with "test" in its name.')

# Set before importing app. Values that already exist are not replaced by .env
os.environ.update(
    DATABASE_URL=URL, FLASK_SECRET_KEY="test-key", GOOGLE_CLIENT_ID="test-client", GOOGLE_CLIENT_SECRET="test-secret",
    GOOGLE_REDIRECT_URI="http://localhost/auth/google/callback", ADMIN_EMAILS="Boss@Example.com",
    ALLOWED_EMAIL_DOMAINS="", STRAVA_MODE="mock", STRAVA_API_BASE="", VERCEL="",
)

from joserfc import jwt
from joserfc.jwk import RSAKey
from PIL import Image

import app as web
import auth
import club
import db
import schedule
from services import strava_service

ROOT = Path(__file__).parent.parent
web.app.testing = True  # a crash inside a page fails the test, instead of only returning a 500
GOOGLE_KEY = RSAKey.generate_key(2048, {"kid": "test"})
GOOGLE = {
    "issuer": "https://accounts.google.com",
    "authorization_endpoint": "https://accounts.google.com/o/oauth2/v2/auth",
    "token_endpoint": "https://oauth2.googleapis.com/token",
    "id_token_signing_alg_values_supported": ["RS256"],
    "jwks": {"keys": [GOOGLE_KEY.as_dict(private=False)]},
}
VENUE = {"lat": "3.055000", "lng": "101.700000"}


DATABASE = db.connect()

# Opening a connection is slow on Windows, and every page opens one. So pages hand theirs back here
# instead of closing it, and the next page uses it again.
IDLE, real_connect = [], db.connect


def reused_connection():
    if IDLE:
        return IDLE.pop()
    connection = real_connect()
    connection.close = lambda: IDLE.append(connection)
    return connection


db.connect = reused_connection


def tearDownModule():
    for connection in (DATABASE, *IDLE):
        type(connection).close(connection)


def sql(query, *values):
    cursor = DATABASE.execute(query, values)
    return cursor.fetchall() if cursor.description else None


class Browser:
    """A visitor with their own cookies. post() takes the CSRF token from the page, like a real form."""

    def __init__(self):
        self.client = web.app.test_client()
        self.saved_token = None

    def get(self, url):
        return self.client.get(url)

    def text(self, url):
        return self.get(url).get_data(as_text=True).replace("\u00a0", " ")

    def token(self):
        if self.saved_token is None:
            self.saved_token = re.search(r'name="csrf_token" value="([^"]+)"', self.text("/"))[1]
        return self.saved_token

    def post(self, url, data=None, **options):
        return self.client.post(url, data={**(data or {}), "csrf_token": self.token()}, **options)

    # Goes through the real login code. Only Google's own reply is made here, signed with a test key.
    # The login starts a new cookie, so the old CSRF token stops working.
    def google(self, sub="1", email="ana@example.com", name="Ana Runner", start="/auth/google", state=None, claims=None, key=GOOGLE_KEY):
        self.saved_token = None
        with mock.patch.object(auth.oauth.google, "load_server_metadata", return_value=GOOGLE):
            sent_to = parse_qs(urlparse(self.get(start).location).query)
            now = int(time.time())
            id_token = jwt.encode({"alg": "RS256", "kid": "test"}, {
                "iss": GOOGLE["issuer"], "aud": "test-client", "sub": sub, "email": email, "email_verified": True,
                "name": name, "picture": "https://lh3.googleusercontent.com/a/photo", "iat": now, "exp": now + 600,
                "nonce": sent_to["nonce"][0], **(claims or {}),
            }, key)
            with mock.patch.object(auth.oauth.google, "fetch_access_token", return_value={"id_token": id_token, "token_type": "Bearer"}):
                return self.get(f"/auth/google/callback?code=x&state={state or sent_to['state'][0]}")


def profile_form(**changes):
    return {"tp_id": "TP123456", "display_name": "Ana Runner", "default_pace_group": "Medium", **changes}


def member(number=1, **changes):
    browser = Browser()
    browser.google(sub=str(number), email=f"member{number}@example.com", name=f"Member {number}")
    reply = browser.post("/onboarding", profile_form(tp_id=f"tp{number:06}", display_name=f"Member {number}", **changes))
    assert reply.status_code == 302, reply.get_data(as_text=True)
    return browser


def admin():
    browser = Browser()
    browser.google(sub="boss", email="boss@example.com", name="The Boss")
    return browser


def open_session(browser):
    return browser.post("/close-group", {"action": "save_session", "session_number": "1", "location": "Test Park", "geofence_m": "200", **VENUE})


def photo(size=(600, 400), format="JPEG", **options):
    data = io.BytesIO()
    Image.new("RGB", size, "teal").save(data, format, **options)
    data.seek(0)
    return data


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sql("DROP SCHEMA public CASCADE")
        sql("CREATE SCHEMA public")
        sql((ROOT / "schema.sql").read_text(encoding="utf-8"))
        for file in sorted((ROOT / "migrations").glob("*.sql")):
            sql(file.read_text(encoding="utf-8"))

    def setUp(self):
        sql("DELETE FROM strava_activities; DELETE FROM strava_connections; DELETE FROM session_attendees;"
            "DELETE FROM sessions; DELETE FROM runners; DELETE FROM users; DELETE FROM avatars")

    def assertGoesTo(self, reply, path):
        self.assertEqual(reply.status_code, 302, reply.get_data(as_text=True)[:300])
        self.assertEqual(reply.location, path)


class SignIn(Case):
    def test_private_pages_need_a_login(self):
        for url, page in (("/checkin", "checkin"), ("/finish", "finish"), ("/profile", "profile.profile"), ("/my-runs", "profile.my_runs"),
                          ("/plan-runs", "plan_runs"), ("/close-group", "close_group"), ("/assign-pacer", "assign_pacer"), ("/search", "search_runner")):
            self.assertGoesTo(Browser().get(url), f"/login?next={page}")
        self.assertEqual(urlparse(Browser().get("/onboarding").location).path, "/login")

    def test_public_pages_stay_open(self):
        for url in ("/", "/leaderboard", "/pace-groups", "/sessions", "/login"):
            self.assertEqual(Browser().get(url).status_code, 200, url)

    def test_visitors_see_the_landing_page_and_members_see_home(self):
        visitor = Browser()
        landing = visitor.text("/")
        self.assertIn("page-landing", landing)
        self.assertIn('href="/auth/google"', landing)
        photos = set(re.findall(r'src="/static/(photos/[^"]+)"', landing))
        self.assertEqual(len(photos), 9)
        # Every photo, icon and stylesheet the public pages ask for is really there
        for page in (landing, visitor.text("/login")):
            for file in set(re.findall(r"/static/([\w./-]+)", page)):
                self.assertTrue((ROOT / "static" / file).is_file(), file)

        ana = member(1)
        home = ana.text("/")
        self.assertIn("page-home", home)
        self.assertNotIn('href="/auth/google"', home)
        self.assertNotIn("total-number", home)
        ana.post("/logout")
        self.assertIn("page-landing", ana.text("/"))

    def test_first_login_goes_through_onboarding_then_to_the_page_they_wanted(self):
        ana = Browser()
        ana.get("/checkin")
        ana.get("/login?next=checkin")
        self.assertGoesTo(ana.google(), "/onboarding")
        user = sql("SELECT * FROM users")[0]
        self.assertEqual((user["google_sub"], user["email"], user["display_name"], user["role"], user["profile_completed"]),
                         ("1", "ana@example.com", "Ana Runner", "runner", False))
        self.assertGoesTo(ana.get("/checkin"), "/onboarding")
        self.assertGoesTo(ana.get("/profile"), "/onboarding")
        self.assertIn('value="Ana Runner"', ana.text("/onboarding"))
        ana.get("/checkin")
        self.assertGoesTo(ana.post("/onboarding", profile_form()), "/checkin")
        self.assertEqual(ana.get("/checkin").status_code, 200)

    def test_returning_login_keeps_the_account_even_if_the_email_changes(self):
        member(1)
        again = Browser()
        self.assertGoesTo(again.google(sub="1", email="new@example.com", name="Google Name"), "/")
        users = sql("SELECT email, display_name FROM users")
        self.assertEqual(users, [{"email": "new@example.com", "display_name": "Member 1"}])

    def test_accounts_are_never_joined_by_email(self):
        member(1)
        other = Browser()
        self.assertGoesTo(other.google(sub="999", email="member1@example.com"), "/login")
        self.assertEqual(len(sql("SELECT 1 FROM users")), 1)
        self.assertGoesTo(other.get("/profile"), "/login?next=profile.profile")

    def test_bad_google_replies_are_refused(self):
        stranger = RSAKey.generate_key(2048, {"kid": "test"})
        for label, options in {
            "wrong state": {"state": "made-up"},
            "wrong nonce": {"claims": {"nonce": "old"}},
            "for another app": {"claims": {"aud": "someone-else"}},
            "from another issuer": {"claims": {"iss": "https://evil.example"}},
            "expired": {"claims": {"exp": int(time.time()) - 3600}},
            "signed by someone else": {"key": stranger},
            "email not verified": {"claims": {"email_verified": False}},
        }.items():
            with self.subTest(label):
                browser = Browser()
                self.assertGoesTo(browser.google(**options), "/login")
                self.assertIn('role="alert"', browser.text("/login"))
                self.assertEqual(sql("SELECT 1 FROM users"), [])

    def test_a_callback_link_cannot_be_used_twice_or_by_someone_else(self):
        self.assertGoesTo(Browser().get("/auth/google/callback?code=x&state=y"), "/login")
        self.assertGoesTo(Browser().get("/auth/google/callback?error=access_denied"), "/login")

    def test_allowed_domains(self):
        with mock.patch.dict(os.environ, ALLOWED_EMAIL_DOMAINS="uni.example, Mail.Uni.Example"):
            self.assertGoesTo(Browser().google(email="a@example.com"), "/login")
            self.assertGoesTo(Browser().google(email="a@notuni.example"), "/login")
            self.assertGoesTo(Browser().google(email="a@mail.uni.example"), "/onboarding")

    def test_next_never_leaves_the_site(self):
        member(1)
        for bad in ("https://evil.example", "//evil.example", "/\\evil.example", "auth.logout", "nope"):
            browser = Browser()
            browser.get("/login?next=" + bad)
            self.assertGoesTo(browser.google(sub="1", email="member1@example.com"), "/")

    def test_logout_needs_post_and_ends_the_login(self):
        ana = member(1)
        self.assertEqual(ana.get("/logout").status_code, 405)
        self.assertGoesTo(ana.post("/logout"), "/")
        self.assertGoesTo(ana.get("/profile"), "/login?next=profile.profile")

    def test_cookie_holds_no_personal_details(self):
        ana = member(1)
        ana.get("/profile")
        with ana.client.session_transaction() as cookie:
            self.assertEqual(set(cookie) - {"_permanent", "csrf_token", "_flashes"}, {"user_id"})


class Admins(Case):
    def test_admin_pages(self):
        ana, boss = member(1), admin()
        for url in ("/close-group", "/assign-pacer", "/search"):
            self.assertEqual(ana.get(url).status_code, 403)
            self.assertEqual(boss.get(url).status_code, 200)
        self.assertNotIn("/assign-pacer", ana.text("/"))
        self.assertIn("/assign-pacer", boss.text("/"))
        self.assertEqual(ana.post("/assign-pacer", {"tp_id": "tp000001"}).status_code, 403)
        self.assertFalse(sql("SELECT pacer FROM runners")[0]["pacer"])

    def test_an_old_pin_cookie_opens_nothing(self):
        visitor, ana = Browser(), member(1)
        for browser in (visitor, ana):
            with browser.client.session_transaction() as cookie:
                cookie["is_admin"] = True
        self.assertEqual(visitor.get("/search").status_code, 302)
        self.assertEqual(ana.get("/search").status_code, 403)
        self.assertEqual(visitor.get("/admin/login").status_code, 404)

    def test_removing_an_admin_works_straight_away(self):
        boss = admin()
        self.assertEqual(boss.get("/search").status_code, 200)
        self.assertEqual(sql("SELECT role FROM users")[0]["role"], "admin")
        with mock.patch.dict(os.environ, ADMIN_EMAILS=""):
            self.assertEqual(boss.get("/search").status_code, 403)
        self.assertEqual(sql("SELECT role FROM users")[0]["role"], "runner")

    def test_pacer_badge_and_role_agree(self):
        ana, boss = member(1), admin()
        boss.post("/assign-pacer", {"tp_id": "tp000001"})
        self.assertEqual(sql("SELECT role FROM users WHERE google_sub = '1'")[0]["role"], "pacer")
        self.assertEqual(ana.get("/search").status_code, 403)
        boss.post("/assign-pacer", {"tp_id": "tp000001"})
        self.assertEqual(sql("SELECT role FROM users WHERE google_sub = '1'")[0]["role"], "runner")


class Profiles(Case):
    def new(self, number=1):
        browser = Browser()
        browser.google(sub=str(number), email=f"m{number}@example.com")
        return browser

    def test_tp_number_is_tidied(self):
        for number, typed in enumerate((" tp 123 450 ", "TP123451", "Tp123452"), start=1):
            self.assertEqual(self.new(number).post("/onboarding", profile_form(tp_id=typed)).status_code, 302)
        self.assertEqual([r["tp_id"] for r in sql("SELECT tp_id FROM runners ORDER BY tp_id")], ["tp123450", "tp123451", "tp123452"])
        self.assertIn("TP123451", self.login_again("2").text("/profile"))

    def login_again(self, sub):
        browser = Browser()
        browser.google(sub=sub, email=f"m{sub}@example.com")
        return browser

    def test_bad_values_are_explained_and_nothing_is_saved(self):
        ana = self.new()
        for field, value in (("tp_id", ""), ("tp_id", "123456"), ("tp_id", "tp12345"), ("tp_id", "tp1234567"), ("tp_id", "tp١٢٣٤٥٦"),
                             ("display_name", "   "), ("display_name", "x" * 61), ("display_name", "Ana TP123456"), ("display_name", "\u200b"),
                             ("default_pace_group", ""), ("default_pace_group", "fast_group"), ("preferred_distance_km", "0"), ("preferred_distance_km", "6"),
                             ("weekly_goal_km", "-5"), ("weekly_goal_km", "2.5"), ("weekly_goal_km", "201"), ("weekly_goal_km", "٣"),
                             ("phone", "call me"), ("phone", "123")):
            with self.subTest(field=field, value=value):
                reply = ana.post("/onboarding", profile_form(**{field: value}))
                page = reply.get_data(as_text=True)
                self.assertEqual(reply.status_code, 400)
                self.assertIn(f'id="{field}-error"', page)
                self.assertIn('role="alert"', page)
        self.assertIn('id="emergency_contact_phone-error"', ana.post("/onboarding", profile_form(emergency_contact_name="Mum")).get_data(as_text=True))
        self.assertIn('id="emergency_contact_name-error"', ana.post("/onboarding", profile_form(emergency_contact_phone="0123456789")).get_data(as_text=True))
        self.assertEqual(sql("SELECT 1 FROM runners"), [])
        self.assertFalse(sql("SELECT profile_completed FROM users")[0]["profile_completed"])

    def test_typed_values_survive_an_error_and_are_escaped(self):
        page = self.new().post("/onboarding", profile_form(tp_id="nope", display_name='<b>"Ana"', phone="+60 12 345 6789")).get_data(as_text=True)
        self.assertIn("&lt;b&gt;&#34;Ana&#34;", page)
        self.assertNotIn('<b>"Ana"', page)
        self.assertIn('value="+60 12 345 6789"', page)

    def test_a_taken_tp_number(self):
        member(1)
        reply = self.new(2).post("/onboarding", profile_form(tp_id="TP 000001"))
        self.assertEqual(reply.status_code, 400)
        self.assertIn("already registered", reply.get_data(as_text=True))
        self.assertEqual(len(sql("SELECT 1 FROM runners")), 1)

    def test_two_people_claiming_one_tp_number_at_once(self):
        people = [self.new(n) for n in range(1, 7)]
        tokens = [p.token() for p in people]
        gate, codes = threading.Barrier(len(people)), []

        def claim(person, token):
            gate.wait()
            codes.append(person.client.post("/onboarding", data=profile_form(csrf_token=token)).status_code)
        threads = [threading.Thread(target=claim, args=pair) for pair in zip(people, tokens)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(sorted(codes), [302, 400, 400, 400, 400, 400])
        self.assertEqual(len(sql("SELECT 1 FROM runners")), 1)
        self.assertEqual(len(sql("SELECT 1 FROM users WHERE profile_completed")), 1)

    def test_tp_number_can_change_until_the_first_check_in(self):
        ana = member(1)
        self.assertGoesTo(ana.post("/profile", profile_form(tp_id="tp000009", display_name="New Name")), "/profile")
        self.assertEqual(sql("SELECT tp_id, name FROM runners"), [{"tp_id": "tp000009", "name": "New Name"}])
        open_session(admin())
        ana.post("/checkin", {"pace_choice": "Fast", "distance": "3", **VENUE})
        ana.post("/profile", profile_form(tp_id="tp777777"))
        self.assertEqual(sql("SELECT tp_id FROM runners")[0]["tp_id"], "tp000009")
        self.assertNotIn('name="tp_id"', ana.text("/profile"))

    def test_a_deleted_runner_goes_back_to_onboarding(self):
        ana = member(1)
        sql("DELETE FROM runners")
        self.assertGoesTo(ana.get("/checkin"), "/onboarding")
        self.assertEqual(ana.get("/onboarding").status_code, 200)
        self.assertGoesTo(ana.post("/onboarding", profile_form()), "/checkin")

    def test_private_details_are_only_for_the_owner_and_admins(self):
        private = {"phone": "+60 11 1111 1111", "emergency_contact_name": "Secret Mum", "emergency_contact_phone": "+60 22 2222 2222"}
        ana, ben, boss = member(1, **private), member(2), admin()
        open_session(boss)
        ana.post("/checkin", {"pace_choice": "Fast", "distance": "3", **VENUE})
        sql("UPDATE runners SET total_km = 5 WHERE tp_id = 'tp000001'")
        secrets = [*private.values(), "member1@example.com", "tp000001", "TP000001"]
        for browser in (Browser(), ben):
            for url in ("/", "/leaderboard", "/leaderboard?period=all", "/pace-groups", "/sessions", "/profile", "/my-runs", "/checkin", "/finish"):
                page = browser.text(url)
                for secret in secrets:
                    self.assertNotIn(secret, page, url)
        self.assertIn("Member 1", Browser().text("/leaderboard?period=all"))
        own, found = ana.text("/profile"), boss.post("/search", {"query": "Member 1"}).get_data(as_text=True)
        for secret in private.values():
            self.assertIn(secret, own)
            self.assertIn(secret, found)
        self.assertEqual(ben.post("/search", {"query": "Member 1"}).status_code, 403)

    def test_google_id_and_tokens_never_reach_a_page(self):
        ana = Browser()
        ana.google(sub="987654321012345")
        ana.post("/onboarding", profile_form())
        ana.post("/integrations/strava/connect", follow_redirects=True)
        for url in ("/", "/profile", "/my-runs", "/leaderboard"):
            page = ana.text(url)
            for secret in ("987654321012345", "mock-access", "mock-refresh", "test-secret"):
                self.assertNotIn(secret, page, url)


class Photos(Case):
    def upload(self, browser, data, name="me.jpg", mimetype="image/jpeg", **changes):
        return browser.post("/profile", {**profile_form(tp_id="tp000001"), "avatar": (data, name, mimetype), **changes}, content_type="multipart/form-data")

    def key(self):
        return sql("SELECT custom_avatar_path FROM users")[0]["custom_avatar_path"]

    def test_upload_replace_and_remove(self):
        ana = member(1)
        for format, name, mimetype in (("JPEG", "a.JPG", "image/jpeg"), ("PNG", "a.png", "image/png"), ("WEBP", "a.webp", "image/webp")):
            self.assertGoesTo(self.upload(ana, photo(format=format), name, mimetype), "/profile")
        self.assertEqual(len(sql("SELECT 1 FROM avatars")), 1)
        reply = Browser().get("/avatars/" + self.key())
        self.assertEqual((reply.status_code, reply.mimetype, reply.headers["X-Content-Type-Options"]), (200, "image/webp", "nosniff"))
        self.assertEqual(Image.open(io.BytesIO(reply.data)).size, (256, 256))
        self.assertIn(self.key(), ana.text("/profile"))
        ana.post("/profile", profile_form(tp_id="tp000001", remove_avatar="1"))
        self.assertIsNone(self.key())
        self.assertEqual(sql("SELECT 1 FROM avatars"), [])
        self.assertIn("googleusercontent", ana.text("/profile"))

    def test_hidden_location_data_is_removed(self):
        exif = Image.Exif()
        exif[0x010F] = "SecretCamera"
        exif.get_ifd(0x8825)[2] = (3.0, 3.0, 3.0)
        ana = member(1)
        self.upload(ana, photo(exif=exif))
        saved = Browser().get("/avatars/" + self.key()).data
        self.assertNotIn(b"SecretCamera", saved)
        self.assertEqual(dict(Image.open(io.BytesIO(saved)).getexif()), {})

    def test_bad_files_are_refused(self):
        ana = member(1)
        for label, data, name, mimetype in (
            ("wrong type", photo(format="GIF"), "a.gif", "image/gif"), ("a page called .jpg", io.BytesIO(b"<script>alert(1)</script>"), "a.jpg", "image/jpeg"),
            ("a gif called .jpg", photo(format="GIF"), "a.jpg", "image/jpeg"), ("cut short", io.BytesIO(photo().read()[:300]), "a.jpg", "image/jpeg"),
            ("over 4 MB", io.BytesIO(b"x" * (4 * 1024 * 1024 + 1)), "a.jpg", "image/jpeg"), ("too many pixels", photo((9000, 6000), "PNG"), "a.png", "image/png"),
        ):
            with self.subTest(label):
                reply = self.upload(ana, data, name, mimetype)
                self.assertEqual(reply.status_code, 400)
                self.assertIn('id="avatar-error"', reply.get_data(as_text=True))
        self.assertEqual(self.upload(ana, io.BytesIO(b"x" * 6_000_000)).status_code, 413)
        self.assertEqual(sql("SELECT 1 FROM avatars"), [])

    def test_photo_addresses_only_reach_photos(self):
        for bad in ("nope.webp", "..%2f.env", "0" * 32 + ".png", "0" * 32 + ".webp"):
            self.assertEqual(Browser().get("/avatars/" + bad).status_code, 404)


class Runs(Case):
    def setUp(self):
        super().setUp()
        self.boss = admin()
        open_session(self.boss)

    def check_in(self, browser, distance="3", pace="Fast", **place):
        return browser.post("/checkin", {"pace_choice": pace, "distance": distance, **(place or VENUE)})

    def earlier(self, minutes, tp_id="tp000001"):
        sql("UPDATE session_attendees SET check_in_time = check_in_time - make_interval(mins => %s) WHERE tp_id = %s", minutes, tp_id)

    def runner(self, tp_id="tp000001"):
        return sql("SELECT r.total_km, r.session_count, a.status, a.flags, a.distance FROM runners r JOIN session_attendees a USING (tp_id) WHERE tp_id = %s", tp_id)[0]

    def test_a_clean_run_counts_once(self):
        ana = member(1)
        self.assertGoesTo(self.check_in(ana), "/finish")
        self.assertIn("data-toast-region", ana.text("/finish"))
        self.assertNotIn("data-toast-region", ana.text("/finish"))
        self.earlier(20)
        for _ in range(2):
            self.assertGoesTo(ana.post("/finish", {"action": "finish", "distance": "4", **VENUE}), "/finish")
        self.assertEqual(self.runner(), {"total_km": 4, "session_count": 1, "status": "verified", "flags": [], "distance": 4})
        self.assertIn("4 km run by the club", Browser().text("/leaderboard"))

    def test_the_form_cannot_check_in_someone_else(self):
        ana = member(1)
        member(2)
        ana.post("/checkin", {"tp_id": "tp000002", "name": "Hacker", "pace_choice": "Fast", "distance": "3", **VENUE})
        self.assertEqual(sql("SELECT tp_id FROM session_attendees"), [{"tp_id": "tp000001"}])
        self.assertEqual(sql("SELECT name FROM runners ORDER BY id")[0]["name"], "Member 1")

    def test_flags_need_an_admin(self):
        ana = member(1)
        self.check_in(ana, lat="", lng="")
        ana.post("/finish", {"action": "finish", "distance": "3", **VENUE})
        run = self.runner()
        self.assertEqual((run["status"], sorted(run["flags"]), run["total_km"]), ("pending_review", ["no_gps", "too_fast"], 0))
        self.boss.post("/close-group", {"action": "complete_group", "pace": "Fast"})
        self.assertEqual(self.runner()["status"], "pending_review")
        self.boss.post("/close-group", {"action": "approve", "tp_id": "tp000001"})
        self.assertEqual((self.runner()["status"], self.runner()["total_km"]), ("verified", 3))

    def test_complete_group_and_reject(self):
        for number in (1, 2):
            self.check_in(member(number))
        self.boss.post("/close-group", {"action": "reject", "tp_id": "tp000002"})
        self.boss.post("/close-group", {"action": "complete_group", "pace": "Fast"})
        self.assertEqual((self.runner()["status"], self.runner()["total_km"]), ("verified", 3))
        self.assertEqual((self.runner("tp000002")["status"], self.runner("tp000002")["total_km"]), ("rejected", 0))

    def test_check_in_rules(self):
        ana = member(1, preferred_distance_km="4")
        page = ana.text("/checkin")
        self.assertRegex(page, r'name="pace_choice" value="Medium" required checked')
        self.assertRegex(page, r'name="distance" value="4" required checked')
        self.assertEqual(self.check_in(ana, distance="9").status_code, 400)
        self.assertEqual(self.check_in(ana, pace="Turbo").status_code, 400)
        self.check_in(ana)
        self.assertIn("already checked in", self.check_in(ana).get_data(as_text=True))
        self.assertIn("checked in today", ana.text("/checkin"))
        self.assertEqual(len(sql("SELECT 1 FROM session_attendees")), 1)

    def test_check_in_is_closed_without_a_session(self):
        sql("DELETE FROM sessions")
        self.assertEqual(self.check_in(member(1)).status_code, 400)

    def test_a_run_over_midnight_can_still_be_finished(self):
        ana = member(1)
        self.check_in(ana)
        sql("UPDATE session_attendees SET run_date = run_date - 1, check_in_time = check_in_time - interval '1 day'")
        self.assertIn("I'm finished", ana.text("/finish"))
        sql("UPDATE session_attendees SET run_date = run_date - 1")
        self.assertIn("No run to finish", ana.text("/finish"))


class Planning(Case):
    """Planned runs, with the clock fixed. Thursday 14 January 2027 is run day."""

    DAY = "2027-01-14"

    def setUp(self):
        super().setUp()
        self.clock(self.DAY, "12:00")
        self.boss = admin()

    # Every file that asks for the time gets this one
    def clock(self, day, time_of_day):
        moment = datetime.fromisoformat(f"{day}T{time_of_day}:00+08:00")
        for module in (web, club, schedule):
            patch = mock.patch.object(module, "now", return_value=moment)
            patch.start()
            self.addCleanup(patch.stop)

    def plan(self, **changes):
        return self.boss.post("/plan-runs", {"action": "plan", "date": self.DAY, "start_time": "18:00", "weeks": "1", "location": "Test Park", **changes})

    def days(self):
        return [(s["session_number"], s["date"].isoformat(), s["cancelled"]) for s in sql("SELECT * FROM sessions ORDER BY date")]

    def check_in(self, browser, **place):
        return browser.post("/checkin", {"pace_choice": "Fast", "distance": "3", **(place or VENUE)})

    def test_only_admins_can_plan(self):
        ana = member(1)
        self.assertEqual(ana.get("/plan-runs").status_code, 403)
        self.assertEqual(ana.post("/plan-runs", {"action": "plan", "date": self.DAY, "start_time": "18:00", "weeks": "1", "location": "X"}).status_code, 403)
        ana.post("/logout")
        self.assertGoesTo(ana.get("/plan-runs"), "/login?next=plan_runs")
        self.assertEqual(self.days(), [])

    def test_weekly_runs(self):
        self.assertGoesTo(self.plan(weeks="4"), "/plan-runs")
        self.assertEqual(self.days(), [(1, "2027-01-14", False), (2, "2027-01-21", False), (3, "2027-01-28", False), (4, "2027-02-04", False)])
        # Planning a date again changes it, and adds no second run
        self.plan(date="2027-01-21", start_time="07:30", location="Lake")
        self.assertEqual(len(self.days()), 4)
        changed = sql("SELECT * FROM sessions WHERE date = '2027-01-21'")[0]
        self.assertEqual((changed["session_number"], changed["location"], changed["start_time"].isoformat()), (2, "Lake", "07:30:00"))

    def test_bad_plans_are_explained(self):
        for changes in ({"date": "2027-01-13"}, {"date": "2029-01-01"}, {"date": "soon"}, {"start_time": ""}, {"start_time": "25:00"},
                        {"weeks": "3"}, {"weeks": "x"}, {"location": "  "}, {"location": "x" * 81}):
            reply = self.plan(**changes)
            self.assertEqual(reply.status_code, 400, changes)
            self.assertIn('role="alert"', reply.get_data(as_text=True))
        self.assertIn('value="Kept Park"', self.plan(location="Kept Park", date="").get_data(as_text=True))
        self.assertEqual(self.days(), [])

    def test_check_in_opens_an_hour_before(self):
        ana = member(1)
        self.plan()
        self.assertIn("Next run: Thursday 14 January, 6:00 pm", Browser().text("/"))
        self.assertIn("Check-in opens at 5:00 pm", Browser().text("/"))
        self.assertIn("It opens at 5:00 pm", ana.text("/checkin"))
        self.clock(self.DAY, "16:59")
        self.assertEqual(self.check_in(ana).status_code, 400)
        self.assertEqual(sql("SELECT 1 FROM session_attendees"), [])
        self.clock(self.DAY, "17:00")
        self.assertIn("Check-in is open at Test Park", Browser().text("/"))
        self.assertGoesTo(self.check_in(ana), "/finish")

    def test_tomorrows_run_does_not_open_today(self):
        self.plan(date="2027-01-15", start_time="00:30")
        self.clock(self.DAY, "23:45")
        self.assertEqual(self.check_in(member(1)).status_code, 400)
        page = Browser().text("/sessions")
        self.assertIn("Coming up", page)
        self.assertNotIn("Sessions held", page)

    def test_cancel_and_bring_back(self):
        ana = member(1)
        self.plan(weeks="2")
        self.clock(self.DAY, "17:30")
        self.boss.post("/plan-runs", {"action": "cancel", "date": self.DAY})
        self.assertIn("Thursday 14 January is cancelled", Browser().text("/"))
        self.assertIn("Next run: Thursday 21 January", Browser().text("/"))
        self.assertIn("run is cancelled", ana.text("/checkin"))
        self.assertEqual(self.check_in(ana).status_code, 400)
        self.assertEqual(Browser().get(f"/calendar/{self.DAY}.ics").status_code, 404)
        self.boss.post("/plan-runs", {"action": "restore", "date": self.DAY})
        self.assertGoesTo(self.check_in(ana), "/finish")
        # Not once someone is running, and planning again leaves that run alone too
        self.boss.post("/plan-runs", {"action": "cancel", "date": self.DAY})
        self.plan(location="Elsewhere")
        self.assertEqual(sql("SELECT location, cancelled FROM sessions WHERE date = %s", self.DAY), [{"location": "Test Park", "cancelled": False}])

    def test_past_runs_cannot_be_cancelled(self):
        self.plan()
        self.clock("2027-01-15", "09:00")
        self.boss.post("/plan-runs", {"action": "cancel", "date": self.DAY})
        self.assertEqual(self.days(), [(1, self.DAY, False)])

    def test_a_venue_is_located_once(self):
        self.plan(weeks="2")
        self.boss.post("/close-group", {"action": "save_session", "session_number": "1", "location": "Test Park", "geofence_m": "300", "start_time": "18:00", **VENUE})
        self.plan(date="2027-02-18", location="test park")
        self.plan(date="2027-02-25", location="Other Park")
        self.assertEqual([(s["lat"], s["geofence_m"]) for s in sql("SELECT lat, geofence_m FROM sessions ORDER BY date")],
                         [(3.055, 300), (3.055, 300), (3.055, 300), (None, 200)])
        # A located venue means a clean run needs no approval
        ana = member(1)
        self.clock(self.DAY, "17:30")
        self.check_in(ana)
        self.assertEqual(sql("SELECT status, flags FROM session_attendees"), [{"status": "pending", "flags": []}])

    def test_opening_a_run_on_the_spot_still_works(self):
        self.plan(date="2027-01-21")
        self.assertIn('name="session_number" min="1" step="1" value="2"', self.boss.text("/close-group"))
        self.boss.post("/close-group", {"action": "save_session", "session_number": "2", "location": "Test Park", "geofence_m": "200", **VENUE})
        self.assertGoesTo(self.check_in(member(1)), "/finish")
        # Planned runs are not in the history yet
        page = Browser().text("/sessions")
        self.assertLess(page.index("Thursday 21 January"), page.index("Past runs"))
        self.assertIn("<dt>Sessions held</dt><dd>1</dd>", page)

    def test_calendar_file(self):
        self.plan(location="Lake; north, gate 2")
        reply = Browser().get(f"/calendar/{self.DAY}.ics")
        text = reply.get_data(as_text=True)
        self.assertEqual(reply.mimetype, "text/calendar")
        self.assertIn("DTSTART:20270114T100000Z\r\n", text)  # 6 pm in Malaysia
        self.assertIn("LOCATION:Lake\\; north\\, gate 2\r\n", text)
        for day in ("2027-01-15", "x"):
            self.assertEqual(Browser().get(f"/calendar/{day}.ics").status_code, 404)

    def test_the_home_button_follows_the_runner(self):
        def button(browser):
            return re.search(r'class="btn btn-primary" href="([^"]+)"', browser.text("/"))[1]
        new = Browser()
        self.assertIn("Your first run", new.text("/"))
        new.google(sub="9", email="new@example.com")
        self.assertEqual(button(new), "/onboarding")
        ana = member(1)
        self.assertEqual(button(ana), "/my-runs")
        self.plan()
        self.clock(self.DAY, "17:30")
        self.assertEqual(button(ana), "/checkin")
        self.check_in(ana)
        self.assertIn("Finish run", ana.text("/"))
        self.clock(self.DAY, "18:30")
        self.assertIn("not back yet", self.boss.text("/close-group"))
        ana.post("/finish", {"distance": "3", **VENUE})
        self.assertIn("Today's run", ana.text("/"))
        self.assertNotIn("not back yet", self.boss.text("/close-group"))

    # Runs on the last three Thursdays. Ana ran them all, Ben missed the second.
    def three_runs(self):
        ana, ben = member(1), member(2)
        self.plan(weeks="4")
        sql("UPDATE sessions SET date = date - 21")
        for day, runners in (("2026-12-24", (1, 2)), ("2026-12-31", (1,)), ("2027-01-07", (1, 2))):
            for number in runners:
                sql("INSERT INTO session_attendees (tp_id, run_date, session_id, status, distance, check_in_time) "
                    "SELECT %s, date, id, 'verified', 5, now() FROM sessions WHERE date = %s", f"tp{number:06}", day)
        sql("UPDATE runners SET total_km = 15, session_count = 3 WHERE tp_id = 'tp000001'")
        sql("UPDATE runners SET total_km = 10, session_count = 2 WHERE tp_id = 'tp000002'")
        return ana, ben

    def test_monthly_leaderboard(self):
        self.three_runs()
        month, everything = Browser().text("/leaderboard"), Browser().text("/leaderboard?period=all")
        self.assertIn("10 km run by the club in January", month)  # 5 each, December is left out
        self.assertIn("25 km run by the club so far", everything)
        sql("UPDATE session_attendees SET status = 'pending_review' WHERE run_date = '2027-01-07' AND tp_id = 'tp000002'")
        self.assertNotIn("Member 2", Browser().text("/leaderboard"))
        for page in (month, everything):
            self.assertNotRegex(page.lower(), r"tp\s?0000")

    def test_streak(self):
        ana, ben = self.three_runs()
        streak = lambda browser: int(re.search(r"<dt>Streak</dt><dd>(\d+)", browser.text("/my-runs"))[1])
        self.assertEqual((streak(ana), streak(ben)), (3, 1))
        # Today's run doesn't end a streak before it is verified
        self.clock(self.DAY, "17:30")
        self.check_in(ana)
        self.assertEqual((streak(ana), streak(ben)), (3, 1))
        self.clock("2027-01-15", "09:00")
        self.assertEqual((streak(ana), streak(ben)), (0, 0))

    # On a run day the photo on the home page is behind twelve ribs of glass, and each runner who checks in opens one
    def test_home_photo_clears_as_runners_check_in(self):
        shut = lambda browser: browser.text("/").count('class="shut"')
        ana, ben = member(1), member(2)
        self.assertEqual(shut(ana), 0)  # no run today, so nothing is hidden
        self.plan()
        self.clock(self.DAY, "17:30")
        self.assertEqual(shut(ana), 12)
        self.check_in(ana)
        self.assertEqual(shut(ben), 11)
        self.check_in(ben)
        self.assertEqual(shut(ana), 10)

    def test_every_page_has_the_files_it_asks_for(self):
        ana, new = member(1), Browser()
        new.google(sub="9", email="new@example.com")
        self.plan()
        self.clock(self.DAY, "17:30")
        pages = [ana.text("/checkin")]
        self.check_in(ana)
        pages += [ana.text(url) for url in ("/", "/finish", "/leaderboard", "/pace-groups", "/sessions", "/my-runs", "/profile", "/missing")]
        pages += [self.boss.text(url) for url in ("/plan-runs", "/close-group", "/assign-pacer", "/search")]
        pages += [new.text("/onboarding"), Browser().text("/login")]
        for page in pages:
            files = set(re.findall(r"/static/([\w./-]+)", page))
            self.assertIn("glass.css", files)
            for file in files:
                self.assertTrue((ROOT / "static" / file).is_file(), file)

    def test_landing_page_counts_new_runs_on_top_of_the_old_ones(self):
        def totals():
            page = Browser().text("/")
            return re.search(r'total-number">([\d,]+)<', page)[1], re.search(r"<strong>([\d,]+)\+ km", page)[1]

        self.assertEqual(totals(), ("81", "415"))
        self.three_runs()  # 24 and 31 December are already part of the 81, so only 7 January is new
        self.assertEqual(totals(), ("82", "420"))
        sql("UPDATE sessions SET cancelled = TRUE WHERE date = '2027-01-07'")
        self.assertEqual(totals(), ("81", "415"))

    def test_the_site_opens_before_the_update_is_applied(self):
        sql("ALTER TABLE sessions DROP COLUMN start_time, DROP COLUMN cancelled")
        try:
            sql("INSERT INTO sessions (session_number, date, location) VALUES (1, %s, 'Test Park')", self.DAY)
            for url in ("/", "/sessions", "/leaderboard", "/pace-groups"):
                self.assertEqual(Browser().get(url).status_code, 200, url)
            self.assertGoesTo(self.check_in(member(1)), "/finish")
        finally:
            sql((ROOT / "migrations" / "002_planned_runs.sql").read_text(encoding="utf-8"))


class Strava(Case):
    def setUp(self):
        super().setUp()
        self.ana = member(1)
        open_session(admin())
        self.ana.post("/checkin", {"pace_choice": "Fast", "distance": "3", **VENUE})

    def activities(self):
        return sql("SELECT external_activity_id, is_mock, matched_checkin_id, raw_payload FROM strava_activities ORDER BY external_activity_id")

    def test_whole_mock_cycle(self):
        run_before = sql("SELECT * FROM session_attendees"), sql("SELECT total_km, session_count FROM runners")
        self.assertIn("Not connected", self.ana.text("/profile"))
        self.assertIn("Connected (Mock Mode)", self.ana.post("/integrations/strava/connect", follow_redirects=True).get_data(as_text=True))
        connection = sql("SELECT * FROM strava_connections")[0]
        self.assertTrue(connection["strava_is_mock"] and connection["strava_connected"])
        self.assertIn("1 activity matches", self.ana.post("/integrations/strava/sync", follow_redirects=True).get_data(as_text=True))
        first = self.activities()
        self.assertEqual(len(first), 2)
        self.assertTrue(all(a["is_mock"] and a["external_activity_id"].startswith("mock-") for a in first))
        self.assertEqual([a["matched_checkin_id"] is not None for a in first], [True, False])
        self.assertEqual(first[0]["matched_checkin_id"], run_before[0][0]["id"])
        self.assertIn("1 activity matches", self.ana.post("/integrations/strava/sync", follow_redirects=True).get_data(as_text=True))
        self.assertEqual([a["external_activity_id"] for a in self.activities()], [a["external_activity_id"] for a in first])
        self.assertIn("Verified (Mock)", self.ana.text("/profile"))
        self.assertIn("Strava: Verified (Mock)", self.ana.text("/my-runs"))
        self.assertEqual((sql("SELECT * FROM session_attendees"), sql("SELECT total_km, session_count FROM runners")), run_before)
        self.ana.post("/integrations/strava/disconnect")
        self.assertEqual((sql("SELECT 1 FROM strava_connections"), self.activities()), ([], []))
        self.assertNotIn("Verified (Mock)", self.ana.text("/my-runs"))
        self.ana.post("/integrations/strava/connect", follow_redirects=True)
        self.assertEqual(sql("SELECT strava_athlete_id FROM strava_connections")[0]["strava_athlete_id"], connection["strava_athlete_id"])

    def test_callback_needs_the_right_state_and_permission(self):
        self.assertEqual(self.ana.get("/integrations/strava/callback?code=mock-1&state=x&scope=read,activity:read").status_code, 302)
        for change in (lambda u: u.replace("state=", "state=x"), lambda u: u.replace("activity", "nothing"), lambda u: u + "&error=access_denied"):
            self.ana.get(change(self.ana.post("/integrations/strava/connect").location))
            self.assertEqual(sql("SELECT 1 FROM strava_connections"), [])

    def test_syncing_needs_a_connection(self):
        self.assertIn("Connect Strava first", self.ana.post("/integrations/strava/sync", follow_redirects=True).get_data(as_text=True))

    def test_mock_mode_is_admin_only_on_the_live_site(self):
        with mock.patch.dict(os.environ, VERCEL="1"):
            self.assertNotIn("Strava", self.ana.text("/profile"))
            self.assertEqual(self.ana.post("/integrations/strava/connect").status_code, 404)

    def test_matching_rules(self):
        start = club.now()
        checkin = {"check_in_time": start, "distance": 3}
        good = {"sport_type": "Run", "distance_m": 3000, "start_date": start}
        match = lambda **changes: strava_service.match_activity_to_checkin({**good, **changes}, checkin)
        self.assertTrue(match() and match(distance_m=2500) and match(distance_m=3500) and match(sport_type="TrailRun"))
        self.assertTrue(match(start_date=start - timedelta(minutes=30)) and match(start_date=start + timedelta(hours=3)))
        self.assertFalse(match(distance_m=2499) or match(distance_m=3501) or match(sport_type="Ride"))
        self.assertFalse(match(start_date=start - timedelta(minutes=31)) or match(start_date=start + timedelta(hours=3, minutes=1)))
        self.assertFalse(match(start_date=start + timedelta(days=1)))
        self.assertFalse(strava_service.match_activity_to_checkin(good, {"check_in_time": None, "distance": 3}))


class StravaLive(Case):
    """Live mode, with Strava's replies made up here."""

    def setUp(self):
        super().setUp()
        from cryptography.fernet import Fernet
        settings = dict(STRAVA_MODE="live", STRAVA_CLIENT_ID="77", STRAVA_CLIENT_SECRET="live-secret",
                        STRAVA_REDIRECT_URI="https://club.example/integrations/strava/callback", STRAVA_TOKEN_KEY=Fernet.generate_key().decode())
        patch = mock.patch.dict(os.environ, settings)
        patch.start()
        self.addCleanup(patch.stop)
        self.ana = member(1)
        open_session(admin())
        self.ana.post("/checkin", {"pace_choice": "Fast", "distance": "3", **VENUE})
        self.calls, self.status, self.expires = [], 200, time.time() + 9999
        patch = mock.patch.object(strava_service.requests, "request", self.strava)
        patch.start()
        self.addCleanup(patch.stop)

    def strava(self, method, url, **options):
        self.calls.append((method, url, options))
        reply = mock.Mock(status_code=self.status, ok=self.status < 400)
        if "token" in url:
            reply.json.return_value = {"access_token": f"access-{len(self.calls)}", "refresh_token": f"refresh-{len(self.calls)}", "expires_at": self.expires, "athlete": {"id": 555}}
        else:
            reply.json.return_value = [{"id": 1234567890123, "name": "Evening Run", "sport_type": "Run", "distance": 3050.5, "moving_time": 1000, "elapsed_time": 1100,
                                        "start_date": club.now().astimezone(strava_service.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                        "start_latlng": [3.05, 101.7], "end_latlng": [3.05, 101.7], "map": {"summary_polyline": "secret-map"}}]
        return reply

    def connect(self):
        sent_to = self.ana.post("/integrations/strava/connect").location
        query = parse_qs(urlparse(sent_to).query)
        self.assertTrue(sent_to.startswith("https://www.strava.com/oauth/authorize?"))
        self.assertNotIn("live-secret", sent_to)
        return self.ana.get(f"/integrations/strava/callback?code=abc&scope=read,activity:read&state={query['state'][0]}")

    def test_connect_sync_refresh_disconnect(self):
        self.expires = time.time() + 60
        self.connect()
        saved = sql("SELECT * FROM strava_connections")[0]
        self.assertFalse(saved["strava_is_mock"])
        self.assertNotIn("access-1", saved["strava_access_token"])
        self.assertNotIn("refresh-1", saved["strava_refresh_token"])
        self.ana.post("/integrations/strava/sync")
        self.assertEqual(self.calls[1][2]["data"]["refresh_token"], "refresh-1")
        self.assertEqual(self.calls[2][1], "https://www.strava.com/api/v3/athlete/activities")
        self.assertEqual(self.calls[2][2]["headers"]["Authorization"], "Bearer access-2")
        activity = sql("SELECT * FROM strava_activities")[0]
        self.assertEqual((activity["external_activity_id"], activity["is_mock"]), ("1234567890123", False))
        self.assertIsNotNone(activity["matched_checkin_id"])
        for private in ("latlng", "map", "secret-map"):
            self.assertNotIn(private, str(activity["raw_payload"]))
        page = self.ana.text("/my-runs")
        self.assertIn("Strava: Verified", page)
        self.assertNotIn("Mock", page + self.ana.text("/profile"))
        self.ana.post("/integrations/strava/disconnect")
        self.assertEqual((self.calls[-1][1], self.calls[-1][2]["data"]["token"]), ("https://www.strava.com/oauth/revoke", "access-2"))
        self.assertEqual(sql("SELECT 1 FROM strava_connections"), [])

    def test_strava_problems(self):
        self.connect()
        self.status = 500
        self.ana.post("/integrations/strava/sync")
        self.assertTrue(sql("SELECT strava_connected FROM strava_connections")[0]["strava_connected"])
        self.status = 401
        self.ana.post("/integrations/strava/sync")
        self.assertFalse(sql("SELECT strava_connected FROM strava_connections")[0]["strava_connected"])
        self.assertIn("Connect again", self.ana.text("/profile"))
        self.ana.post("/integrations/strava/disconnect")
        self.assertEqual(sql("SELECT 1 FROM strava_connections"), [])

    def test_one_strava_account_for_one_member(self):
        self.connect()
        self.ana = member(2)
        self.connect()
        self.assertEqual(len(sql("SELECT 1 FROM strava_connections")), 1)

    def test_mock_connections_do_not_count_in_live_mode(self):
        with mock.patch.dict(os.environ, STRAVA_MODE="mock"):
            self.ana.post("/integrations/strava/connect", follow_redirects=True)
            self.ana.post("/integrations/strava/sync")
        self.assertIn("Not connected", self.ana.text("/profile"))
        self.assertNotIn("Verified (Mock)", self.ana.text("/my-runs"))
        self.connect()
        self.assertEqual(sql("SELECT strava_is_mock FROM strava_connections"), [{"strava_is_mock": False}])
        self.assertEqual(sql("SELECT 1 FROM strava_activities"), [])

    def test_missing_or_wrong_settings_stop_the_app(self):
        for change in ({"STRAVA_CLIENT_SECRET": ""}, {"STRAVA_TOKEN_KEY": "short"}, {"STRAVA_MODE": "liev"}):
            with mock.patch.dict(os.environ, change), self.assertRaises(RuntimeError):
                strava_service.check_settings(web.app.logger)
        with mock.patch.dict(os.environ, STRAVA_MODE="mock", VERCEL="1"), self.assertLogs(web.app.logger, "WARNING"):
            strava_service.check_settings(web.app.logger)


class Csrf(Case):
    def test_every_post_route_refuses_a_missing_token(self):
        boss, tested = admin(), 0
        for rule in web.app.url_map.iter_rules():
            if "POST" in rule.methods:
                for data in ({}, {"csrf_token": "made-up"}):
                    self.assertEqual(boss.client.post(rule.rule, data=data).status_code, 400, rule.rule)
                tested += 1
        self.assertGreaterEqual(tested, 10)

    def test_every_form_has_a_token(self):
        for file in (ROOT / "templates").glob("*.html"):
            text = file.read_text(encoding="utf-8")
            forms = len(re.findall(r'<form\b[^>]*method="post"', text))
            tokens = text.count("csrf_token()") + text.count('include "_profile_fields.html"')
            if file.name != "_profile_fields.html":
                self.assertEqual(forms, tokens, file.name)

    def test_a_token_still_works_hours_later(self):
        ana = member(1)
        token = ana.token()
        later = time.time() + 5 * 3600
        with mock.patch("time.time", return_value=later):
            self.assertEqual(ana.client.post("/logout", data={"csrf_token": token}).status_code, 302)


if __name__ == "__main__":
    unittest.main()
