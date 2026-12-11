"""Security fixes from the Dec 2026 review: login sessions, links, headers, passwords.

Each test names what it protects against. See app/sessions.py for how sessions work.
"""
from tests import helpers
from tests.helpers import fresh_db, no_rate_limits, outbox, requires_db  # noqa: F401  (fixtures)
from tests.seed import SEED_PASSWORD

pytestmark = requires_db
V1 = "/api/v1"


def logged_in(email, password=SEED_PASSWORD):
    c = helpers.client()
    r = c.post(f"{V1}/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return c


def _db():
    from app.database import SessionLocal
    return SessionLocal()


# --- Sessions ---------------------------------------------------------------------

def test_cookie_is_lax_secure_httponly_and_lasts_a_week(fresh_db):
    c = helpers.client()
    r = c.post(f"{V1}/auth/login", json={"email": "alice@example.com", "password": SEED_PASSWORD})
    cookie = r.headers["set-cookie"].lower()
    assert "samesite=lax" in cookie and "secure" in cookie and "httponly" in cookie
    assert f"max-age={7 * 24 * 60 * 60}" in cookie


def test_password_change_signs_out_every_other_browser(fresh_db):
    """A stolen cookie stops working once the owner changes their password."""
    laptop, phone = logged_in("alice@example.com"), logged_in("alice@example.com")
    r = laptop.put(f"{V1}/me/password", json={"old_password": SEED_PASSWORD, "new_password": "New-Passw0rd!",
                                              "new_password_confirmed": "New-Passw0rd!"})
    assert r.status_code == 200, r.text
    assert laptop.get(f"{V1}/me").status_code == 200   # the browser that changed it stays in
    assert phone.get(f"{V1}/me").status_code == 401    # every other one is out


def test_password_reset_signs_out_existing_sessions(fresh_db):
    from app.passwords import hash_password
    from app.repositories import users

    c = logged_in("alice@example.com")
    with _db() as db:
        users.set_password_by_email(db, "alice@example.com", hash_password("Reset-Passw0rd!"))
        db.commit()
    assert c.get(f"{V1}/me").status_code == 401


def test_demoted_admin_loses_admin_rights_on_next_request(fresh_db):
    from sqlalchemy import update
    from app.models import RegisteredUsers

    c = logged_in("admin@example.com")
    assert c.get(f"{V1}/admin/validation-log").status_code == 200
    with _db() as db:
        db.execute(update(RegisteredUsers).where(RegisteredUsers.email == "admin@example.com").values(role="teacher"))
        db.commit()
    assert c.get(f"{V1}/admin/validation-log").status_code == 403
    assert c.get(f"{V1}/me").json()["role"] == "teacher"


def test_deleted_account_is_signed_out(fresh_db):
    carol = logged_in("carol@example.com")
    admin = logged_in("admin@example.com")
    r = admin.delete(f"{V1}/admin/users/carol@example.com", headers={"x-admin-secret": "test-admin-secret"})
    assert r.status_code == 200, r.text
    assert carol.get(f"{V1}/me").status_code == 401


def test_session_without_fingerprint_is_not_trusted(fresh_db):
    """Cookies from before this check (or built by hand) carry no fingerprint."""
    c = helpers.client({**helpers.ALICE, "pw": "not-the-fingerprint"})
    assert c.get(f"{V1}/me").status_code == 401


def test_login_drops_whatever_was_in_the_session_before(fresh_db):
    """Nothing planted in a session before login survives it."""
    c = helpers.client({"planted": "x", **helpers.ALICE_PAGE})
    assert c.post(f"{V1}/auth/login", json={"email": "alice@example.com", "password": SEED_PASSWORD}).status_code == 200
    assert "planted" not in helpers.session_of(c)


def test_logout_ends_the_login(fresh_db):
    c = logged_in("alice@example.com")
    assert c.post("/profile/logout/").status_code == 303
    assert c.get(f"{V1}/me").status_code == 401


# --- Routes that must need a login ------------------------------------------------

def test_old_routes_need_a_login(no_rate_limits):
    c = helpers.client()
    assert c.get("/profile/myinfo/").status_code == 401
    assert c.post("/profile/update_password/", data={"old_password": "a", "new_password": "b",
                                                    "new_password_confirmed": "b"}).status_code == 401
    assert c.patch("/forum/post/1/update", json={"title": "t", "content": "c"}).status_code == 401
    assert c.patch("/forum/comment/1/update", data={"content": "c"}).status_code == 401


# --- Wishlist links ---------------------------------------------------------------

def test_wishlist_must_be_a_web_link(fresh_db):
    """A javascript: link in the wishlist button would run the teacher's script for whoever clicks it."""
    c = logged_in("alice@example.com")
    for bad in ("javascript:alert(document.domain)//", " JavaScript:alert(1)", "data:text/html,hi"):
        assert c.patch(f"{V1}/me/teacher-profile", json={"wishlist": bad}).status_code == 400, bad
        assert c.post("/profile/update_wishlist/", data={"wishlist": bad}).status_code == 400, bad
    assert c.patch(f"{V1}/me/teacher-profile",
                   json={"wishlist": "https://www.amazon.com/hz/wishlist/ls/OK"}).status_code == 200


def test_teacher_page_hides_a_wishlist_link_that_is_not_http(fresh_db):
    """Rows saved before the rule above must not render as a live javascript: link either."""
    from sqlalchemy import update
    from app.models import TeacherList

    with _db() as db:
        db.execute(update(TeacherList).where(TeacherList.url_id == "alice1234")
                   .values(wishlist_url="javascript:alert(1)//&tag=h0mer00mher0-20"))
        db.commit()
    html = helpers.client().get("/teacher/alice1234").text
    assert "javascript:" not in html.lower()


# --- Passwords --------------------------------------------------------------------

def test_new_passwords_need_eight_characters(fresh_db):
    c = logged_in("alice@example.com")
    r = c.put(f"{V1}/me/password", json={"old_password": SEED_PASSWORD, "new_password": "short",
                                         "new_password_confirmed": "short"})
    assert r.status_code == 400 and "8 characters" in r.json()["detail"]
    r = helpers.client().post(f"{V1}/auth/register", json={
        "name": "Dana Diaz", "email": "dana@example.com", "phone_number": "5551112222",
        "password": "short", "confirm_password": "short", "state": "Illinois", "county": "Sangamon",
        "district": "Springfield District", "school": "Lincoln Elementary", "recaptcha_response": "ok"})
    assert "8 characters" in r.json()["message"]


# --- Headers and telemetry --------------------------------------------------------

def test_security_headers_on_every_response(no_rate_limits):
    for path in ("/", "/api/v1/locations/states", "/robots.txt"):
        headers = helpers.client().get(path).headers
        assert headers["strict-transport-security"] == "max-age=31536000", path
        assert headers["x-content-type-options"] == "nosniff", path
        assert headers["x-frame-options"] == "SAMEORIGIN", path
        assert headers["referrer-policy"] == "strict-origin-when-cross-origin", path


def test_reset_page_never_loads_analytics(monkeypatch, no_rate_limits):
    """The reset link's token is in the page URL; browser analytics would record it."""
    from app.routers import pages

    monkeypatch.setitem(pages.templates.env.globals, "appinsights_connection_string", "InstrumentationKey=x")
    assert "ApplicationInsights" in helpers.client().get("/about").text
    assert "ApplicationInsights" not in helpers.client().get("/reset-password?token=abc").text
