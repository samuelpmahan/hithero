"""Security rules that must keep holding, whoever changes the code and however.

These are the checks that would have stopped the Dec 2026 problems before they
went live (SameSite=None, raw teacher names in the homepage HTML). Each test
says which kind of mistake it catches. Most run on every route automatically,
so a new route is covered the day it is added.

If one of these fails, the fix is almost never to change the test. Read the
docstring first: it says what the rule protects.
"""
import json
import logging
from pathlib import Path

import pytest
from fastapi.routing import APIRoute

from tests import helpers, testenv
from tests.helpers import fresh_db, outbox, requires_db  # noqa: F401  (fixtures)
from tests.route_requests import fake_request
from tests.test_routes import _flatten, collect_routes

ROOT = testenv.ROOT

# --- 1. Every route says who may call it -------------------------------------------
#
# public  anyone, logged in or not
# login   a logged-in user (teachers may be limited further, e.g. to their district)
# admin   admins only
# secret  the scheduler, with the x-secret-key header
#
# A new route fails test_every_route_is_classified until it is added here, so
# nobody can add a route without deciding who may call it.

ACCESS = {
    # Pages (Slice 4). A private page sends a logged-out visitor to /login (303) and
    # answers the 403 page to the wrong role; old /pages/*.html addresses only redirect.
    **{f"GET {path}": "public" for path in (
        "/about", "/contact", "/donate", "/forgot-password", "/forum", "/forum/posts/{post_id}", "/login",
        "/partners", "/register", "/reset-password", "/robots.txt", "/terms", "/wishlist-setup",
        "/pages/sgo_{name}.html", "/pages/post.html", "/pages/teacher.html",
        *(f"/pages/{name}.html" for name in (
            "403", "404", "about", "admin", "contact", "create", "create_post", "edit_teacher", "forgot", "forum",
            "homepage", "index", "login", "partners", "register", "reset_password", "terms_conditions",
            "update_password", "validation", "wishlist_setup")),
    )},
    **{f"GET {path}": "login" for path in (
        "/account/edit-page", "/account/my-page", "/account/new-page", "/account/password", "/forum/new",
        "/validation")},
    "GET /admin": "admin",
    "GET /": "public",
    "GET /ads.txt": "public",
    "GET /sitemap.xml": "public",
    "GET /{token}": "public",
    "GET /promo/get_promo_info/": "public",
    "POST /api/contact_us/": "public",
    "GET /api/get_states/": "public",
    "GET /api/get_counties/{state}": "public",
    "GET /api/get_districts/{state}/{county}": "public",
    "GET /api/get_schools/{state}/{county}/{district}": "public",
    "GET /api/index_states/": "public",
    "GET /api/index_counties/{state}": "public",
    "GET /api/index_districts/{state}/{county}": "public",
    "GET /api/index_schools/{state}/{county}/{district}": "public",
    "POST /api/index_teachers/": "public",
    "GET /api/random_teacher/": "public",
    "GET /api/teacher_of_the_day": "public",
    "GET /teacher/{url_id}": "public",
    "GET /teacher/{url_id}/qr.svg": "public",
    "GET /teacher/{url_id}/flyer": "public",
    "GET /api/get_teacher_info/": "public",  # the teacher page a visitor opened
    "GET /forum/get_posts": "public",
    "GET /forum/get_post": "public",
    "GET /forum/comments/{post_id}/": "public",
    "POST /profile/register/": "public",
    "POST /profile/login/": "public",
    "POST /profile/logout/": "public",
    "POST /profile/forgot_password/": "public",
    "POST /profile/reset_password/": "public",
    "GET /api/sgo/get_approved_states/": "public",
    "POST /api/sgo/apply/": "public",

    "GET /api/profile/": "login",
    "GET /api/check_access_teacher/": "login",
    "GET /api/teacher_url/": "login",
    "GET /profile/myinfo/": "login",
    "POST /profile/create_teacher_profile/": "login",
    "POST /profile/update_info/": "login",
    "POST /profile/update_password/": "login",
    "POST /profile/update_teacher_image/": "login",
    "POST /profile/update_teacher_name/": "login",
    "POST /profile/update_teacher_school/": "login",
    "POST /profile/update_url_id/": "login",
    "POST /profile/update_wishlist/": "login",
    "GET /api/validation_list/": "login",              # teachers: their own district only
    "POST /validation/validate_user/{user_email}": "login",
    "POST /validation/delete_user/{user_email}": "login",
    "POST /validation/report_user/{user_email}": "login",
    "POST /validation/emailed_user/{user_email}": "login",
    "POST /forum/create_post": "login",
    "POST /forum/posts/{post_id}/comment": "login",
    "POST /forum/posts/{post_id}/vote": "login",
    "PATCH /forum/post/{post_id}/update": "login",     # the author only
    "PATCH /forum/comment/{comment_id}/update": "login",

    "DELETE /forum/post/{post_id}/delete": "admin",
    "DELETE /forum/comment/{comment_id}/delete": "admin",
    "POST /profile/delete/": "admin",
    "POST /admin/add_school/": "admin",
    "POST /admin/create_admin/": "admin",
    "POST /admin/generate_teacher_report/": "admin",
    "GET /api/sgo/admin/states/": "admin",
    "POST /api/sgo/admin/states/": "admin",
    "PATCH /api/sgo/admin/states/{state_code}/status/": "admin",
    "GET /api/sgo/admin/buckets/": "admin",
    "GET /api/sgo/admin/applications/": "admin",
    "POST /api/sgo/admin/applications/{application_id}/approve/": "admin",
    "POST /api/sgo/admin/applications/{application_id}/reject/": "admin",
    "POST /api/sgo/admin/applications/{application_id}/fulfill/": "admin",
    "GET /api/sgo/admin/applications/{application_id}/document/": "admin",

    "POST /internal/run-daily-job": "secret",
    "POST /internal/run-tuesday-job": "secret",
    "POST /internal/run-wednesday-job": "secret",
    "POST /internal/run-thursday-job": "secret",

    # /api/v1 (the current API; pages move to it in PR 3)
    "GET /api/v1/locations/states": "public",
    "GET /api/v1/locations/counties": "public",
    "GET /api/v1/locations/districts": "public",
    "GET /api/v1/locations/schools": "public",
    "GET /api/v1/teachers": "public",
    "GET /api/v1/teachers/search": "public",
    "GET /api/v1/teachers/featured": "public",
    "GET /api/v1/teachers/random": "public",
    "GET /api/v1/teachers/{url_id}": "public",
    "GET /api/v1/teachers/{url_id}/image": "public",
    "GET /api/v1/forum/posts": "public",
    "GET /api/v1/forum/posts/{post_id}": "public",
    "GET /api/v1/forum/posts/{post_id}/comments": "public",
    "GET /api/v1/sgo/states": "public",
    "POST /api/v1/sgo/applications": "public",
    "POST /api/v1/contact": "public",
    "POST /api/v1/auth/register": "public",
    "POST /api/v1/auth/login": "public",
    "POST /api/v1/auth/logout": "public",
    "POST /api/v1/auth/password-reset": "public",
    "POST /api/v1/auth/password-reset/confirm": "public",

    "GET /api/v1/me": "login",
    "GET /api/v1/me/teacher-profile": "login",
    "POST /api/v1/me/teacher-profile": "login",
    "PATCH /api/v1/me/teacher-profile": "login",
    "PUT /api/v1/me/teacher-profile/image": "login",
    "PUT /api/v1/me/password": "login",
    "GET /api/v1/pending-teachers": "login",            # teachers: their own district only
    "POST /api/v1/pending-teachers/{pending_id}/approve": "login",
    "POST /api/v1/pending-teachers/{pending_id}/report": "login",
    "POST /api/v1/pending-teachers/{pending_id}/mark-emailed": "login",
    "DELETE /api/v1/pending-teachers/{pending_id}": "login",
    "POST /api/v1/forum/posts": "login",
    "POST /api/v1/forum/posts/{post_id}/comments": "login",
    "PUT /api/v1/forum/posts/{post_id}/vote": "login",
    "PATCH /api/v1/forum/posts/{post_id}": "login",     # the author only
    "PATCH /api/v1/forum/comments/{comment_id}": "login",

    "DELETE /api/v1/forum/posts/{post_id}": "admin",
    "DELETE /api/v1/forum/comments/{comment_id}": "admin",
    "DELETE /api/v1/admin/users/{email}": "admin",
    "POST /api/v1/admin/admins": "admin",
    "POST /api/v1/admin/schools": "admin",
    "POST /api/v1/admin/reports/teacher-list": "admin",
    "GET /api/v1/admin/validation-log": "admin",
    "GET /api/v1/admin/sgo/buckets": "admin",
    "GET /api/v1/admin/sgo/applications": "admin",
    "GET /api/v1/admin/sgo/applications/{application_id}/document": "admin",
    "POST /api/v1/admin/sgo/applications/{application_id}/approve": "admin",
    "POST /api/v1/admin/sgo/applications/{application_id}/reject": "admin",
    "POST /api/v1/admin/sgo/applications/{application_id}/fulfillment": "admin",

    "POST /api/v1/internal/jobs/{name}": "secret",
}

# Older routes that turn a visitor away with a 200 and a message instead of 401/403.
# Allowed only with exactly this answer, so they can never return data instead.
SOFT_DENIALS = {
    "POST /profile/create_teacher_profile/": {"message": "No user logged in."},
    "POST /profile/update_teacher_image/": {"message": "Permission denied."},
    "GET /profile/myinfo/": {"message": "Your account does not have a database listing"},
}
REFUSED = {401, 403, 404}


def _routes():
    from app.main import app

    for route in _flatten(app.routes):
        if isinstance(route, APIRoute):
            for method in sorted(route.methods):
                yield f"{method} {route.path}", method, route


def _cases(*levels):
    return [pytest.param(key, method, route, id=key) for key, method, route in _routes() if ACCESS.get(key) in levels]


def _assert_refused(key, response):
    if response.status_code in REFUSED:
        return
    if response.status_code == 303 and response.headers["location"].startswith("/login?next="):
        return  # a private page sends the visitor to log in, showing nothing
    if key in SOFT_DENIALS and response.status_code == 200:
        assert response.json() == SOFT_DENIALS[key], f"{key} answered with data"
        return
    pytest.fail(f"{key} answered {response.status_code}: {response.text[:200]}")


def test_every_route_is_classified():
    """Catches: a new route nobody decided the access rule for. Add it to ACCESS."""
    served = {line for line in collect_routes() if not line.startswith("MOUNT ")}
    assert sorted(served - ACCESS.keys()) == [], "classify these routes in ACCESS"
    assert sorted(ACCESS.keys() - served) == [], "these routes no longer exist; remove them from ACCESS"


# --- 2. Anonymous, wrong-role and cron-only routes refuse the wrong caller ----------

@requires_db
@pytest.mark.parametrize("key, method, route", _cases("login", "admin", "secret"))
def test_logged_out_visitors_are_refused(key, method, route, fresh_db):
    """Catches: a route that forgot to check the login (or checks it after acting).
    The request is complete and valid, so the only thing that can stop it is the check."""
    _assert_refused(key, helpers.client().request(method, **fake_request(route)))


@requires_db
@pytest.mark.parametrize("key, method, route", _cases("admin", "secret"))
def test_teachers_are_refused_admin_routes(key, method, route, fresh_db):
    """Catches: an admin route that only checks "logged in", not "admin"."""
    _assert_refused(key, helpers.client(helpers.ALICE).request(method, **fake_request(route)))


@requires_db
@pytest.mark.parametrize("key, method, route", _cases("secret"))
@pytest.mark.parametrize("headers", [{}, {"x-secret-key": "wrong"}])
def test_scheduler_routes_need_the_secret_even_for_admins(key, method, route, headers, fresh_db):
    """Catches: a job route that a logged-in admin (or anyone) can start without the secret."""
    response = helpers.client(helpers.ADMIN).request(method, headers=headers, **fake_request(route))
    assert response.status_code == 403, key


@requires_db
@pytest.mark.parametrize("action", ["validate_user", "delete_user", "report_user", "emailed_user"])
def test_teachers_cannot_act_on_another_districts_signups(action, fresh_db):
    """Catches: validation that trusts the email in the URL (insecure direct object reference).
    Carol teaches in Texas; Pat Pending signed up in Springfield, Illinois."""
    response = helpers.client(helpers.CAROL).post(f"/validation/{action}/pending@example.com")
    assert response.status_code in REFUSED
    assert "pending@example.com" not in helpers.client(helpers.CAROL).get("/api/validation_list/").text


@requires_db
@pytest.mark.parametrize("action", ["approve", "report", "mark-emailed"])
def test_teachers_cannot_act_on_another_districts_signups_by_id(action, fresh_db):
    """The same rule on /api/v1, where sign-ups are addressed by id."""
    from app.database import SessionLocal
    from app.models import NewUsers

    with SessionLocal() as db:
        pending_id = db.query(NewUsers.id).filter(NewUsers.email == "pending@example.com").scalar()
    response = helpers.client(helpers.CAROL).post(f"/api/v1/pending-teachers/{pending_id}/{action}")
    assert response.status_code in REFUSED


@requires_db
def test_only_the_author_edits_a_post(fresh_db):
    """Catches: editing someone else's post by changing the id in the URL. Post 1 is Alice's."""
    response = helpers.client(helpers.BOB).patch("/forum/post/1/update", json={"title": "x", "content": "x"})
    assert response.status_code in REFUSED


# --- 3. Requests started by other websites are refused ------------------------------

def _state_changing_cases():
    return [pytest.param(key, method, route, id=key) for key, method, route in _routes()
            if method in {"POST", "PUT", "PATCH", "DELETE"}]


@pytest.mark.parametrize("key, method, route", _state_changing_cases())
@pytest.mark.parametrize("headers", [
    {"origin": "https://evil.example"},
    {"origin": "null"},                      # sandboxed frames and some redirects
    {"sec-fetch-site": "cross-site"},
], ids=["foreign-origin", "null-origin", "sec-fetch-cross-site"])
def test_cross_site_writes_are_refused(key, method, route, headers):
    """Catches: cross-site request forgery, even if the cookie is ever set back to SameSite=None.
    Runs for every POST/PATCH/DELETE route, as an admin, before any database work."""
    response = helpers.client(helpers.ADMIN).request(method, headers=headers, **fake_request(route))
    assert response.status_code == 403
    assert response.json() == {"detail": "Cross-site request refused."}


def test_our_own_pages_can_still_write():
    """The same check must not block our pages or the scheduler (no Origin header)."""
    for origin in ("https://www.helpteachers.net", "https://helpteachers.net", "https://www.helpstudents.net",
                   "https://testserver"):
        r = helpers.client().post("/profile/logout/", headers={"origin": origin, "sec-fetch-site": "same-origin"})
        assert r.status_code == 303, origin
    assert helpers.client().post("/profile/logout/").status_code == 303


# --- 4. The login cookie and CORS ---------------------------------------------------

def test_login_cookie_flags():
    """Catches: SameSite=None (Dec 5), a cookie readable by page scripts, or one sent over http."""
    cookie = helpers.client().get("/seattlewolf").headers["set-cookie"].lower()
    for flag in ("samesite=lax", "secure", "httponly"):
        assert flag in cookie


@pytest.mark.parametrize("origin", ["https://evil.example", "null", "https://helpteachers.net.evil.example"])
def test_other_websites_cannot_read_api_answers(origin):
    """Catches: CORS opened to "*" or to a look-alike domain. With credentials allowed,
    that would let another site read a logged-in visitor's data."""
    r = helpers.client().options("/api/profile/", headers={"origin": origin, "access-control-request-method": "GET"})
    assert "access-control-allow-origin" not in r.headers
    r = helpers.client().get("/ads.txt", headers={"origin": origin})
    assert "access-control-allow-origin" not in r.headers


def test_security_headers():
    """Catches: losing the headers that stop framing (clickjacking) and type sniffing."""
    headers = helpers.client().get("/ads.txt").headers
    assert headers["x-frame-options"] == "SAMEORIGIN"
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["strict-transport-security"].startswith("max-age=")


# --- 5. Pages don't put user text into HTML unescaped -------------------------------

HTML_SINK_BASELINE = Path(__file__).parent / "golden" / "html_sinks.json"


def _unescaped_html_values(text):
    """Values put into innerHTML / outerHTML / insertAdjacentHTML / document.write
    without escapeHtml(). A heuristic: it reads the source, not the running page."""
    import re

    sink = re.compile(r"(?:\.innerHTML|\.outerHTML)\s*\+?=\s*|\.insertAdjacentHTML\([^,]+,\s*|document\.write\(")
    found = []
    for m in sink.finditer(text):
        rest = text[m.end():]
        if rest.startswith("`"):
            parts = re.findall(r"\$\{([^}]*)\}", rest[: rest.find("`", 1) + 1])
        else:
            expr = re.split(r";|\n", rest, maxsplit=1)[0]
            parts = [p.strip() for p in expr.split("+")
                     if p.strip() and not re.fullmatch(r"""(['"]).*\1""", p.strip())]
        found += [p.strip() for p in parts if not p.strip().startswith("escapeHtml(")]
    return found


def _html_sinks_now():
    pages = sorted((ROOT / "pages").glob("*.html")) + sorted((ROOT / "static").rglob("*.js"))
    counts = {str(p.relative_to(ROOT)): len(_unescaped_html_values(p.read_text(encoding="utf-8"))) for p in pages}
    return {k: v for k, v in counts.items() if v}


def test_no_new_unescaped_values_in_page_html():
    """Catches: the homepage bug (Dec 2026) happening again anywhere: a value written into the
    page as HTML instead of text, which lets a teacher's name run script for every visitor.
    Use textContent, or escapeHtml() around the value. This is a ratchet: today's count per
    file (mostly numbers and our own markup) may go down, never up. When you remove some,
    run UPDATE_GOLDEN=1 pytest tests/test_security_invariants.py to lower the baseline."""
    now = _html_sinks_now()
    if testenv.update_golden():
        baseline = json.loads(HTML_SINK_BASELINE.read_text()) if HTML_SINK_BASELINE.exists() else {}
        grew = {f: n for f, n in now.items() if n > baseline.get(f, 0)} if baseline else {}
        assert grew == {}, "the baseline can only go down"
        HTML_SINK_BASELINE.write_text(json.dumps(now, indent=2, sort_keys=True) + "\n")
        return
    baseline = json.loads(HTML_SINK_BASELINE.read_text())
    grew = {f: (n, baseline.get(f, 0)) for f, n in now.items() if n > baseline.get(f, 0)}
    detail = {f: _unescaped_html_values((ROOT / f).read_text(encoding="utf-8")) for f in grew}
    assert grew == {}, f"new unescaped values in page HTML (now, allowed): {grew}\n{detail}"


# --- 6. Secrets and password hashes never leave the server --------------------------

SECRET_SETTINGS = ("SECRET_KEY", "DATABASE_PASSWORD", "INTERNAL_JOB_SECRET", "admin_secret")


@requires_db
def test_no_secret_or_password_hash_in_any_answer_email_or_log(fresh_db, caplog):
    """Catches: a route or log line that returns a whole database row (password hash
    included), echoes a setting, or logs a secret. Calls every route as a visitor, a
    teacher and an admin, and searches every answer, email and log line."""
    from app.database import SessionLocal
    from app.models import RegisteredUsers

    with SessionLocal() as db:
        hashes = [h for (h,) in db.query(RegisteredUsers.password) if h]
    secrets = [testenv.TEST_ENV[name] for name in SECRET_SETTINGS]
    secrets.append(testenv.TEST_ENV["AZURE_EMAIL_CONNECTION_STRING"].split("accesskey=")[1])
    needles = secrets + hashes
    assert hashes

    caplog.set_level(logging.DEBUG)
    seen = []
    for session in (None, helpers.ALICE, helpers.ADMIN):
        for key, method, route in _routes():
            response = helpers.client(session).request(method, **fake_request(route))
            seen.append((key, response.text))
    seen += [("email", json.dumps(message)) for message in fresh_db.sent]
    seen += [("log", record.getMessage()) for record in caplog.records]
    leaks = [(where, needle[:12]) for where, text in seen for needle in needles if needle in text]
    assert leaks == []
