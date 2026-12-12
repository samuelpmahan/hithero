"""helpstudents.net is public-only (app/hosts.py): the public SGO pages and the
calls they make answer there; every other page is sent to www.helpteachers.net
and every other API call is refused. Default-deny, so a new route is safe
until someone adds it to the list on purpose.
"""
from pathlib import Path

import pytest

from app.hosts import SGO_PUBLIC_PAGES, SGO_PUBLIC_ROUTES
from tests import helpers
from tests.helpers import requires_db

SGO = {"host": "www.helpstudents.net"}
TEACHER = "https://www.helpteachers.net"


def admin_on_sgo_site():
    """An admin's valid login cookie, sent to helpstudents.net (as if someone had
    one there). Even so, nothing admin answers on that domain."""
    return helpers.client(helpers.ADMIN)


def test_sgo_home_is_the_root_of_helpstudents():
    r = helpers.client().get("/", headers=SGO)
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert r.text == Path("pages/sgo_home.html").read_text(encoding="utf-8")


@pytest.mark.parametrize("page", sorted(SGO_PUBLIC_PAGES - {"/"}))
def test_public_sgo_pages_open_on_helpstudents(page):
    assert helpers.client().get(page, headers=SGO).status_code == 200


def test_static_files_open_on_helpstudents():
    assert helpers.client().get("/static/style.css", headers=SGO).status_code == 200


@pytest.mark.parametrize("path", [
    "/pages/sgo_admin.html?state=TX",       # SGO admin pages are teacher-site only
    "/pages/sgo_validation.html",
    "/pages/homepage.html",
    "/pages/login.html",
    "/teacher/alice1234",
    "/seattlewolf",
    "/forum/get_posts",                      # old data routes outside /api/ are page-shaped: redirected, never answered
])
def test_other_pages_go_to_the_teacher_site(path):
    r = admin_on_sgo_site().get(path, headers=SGO)
    assert r.status_code == 307
    assert r.headers["location"] == TEACHER + path
    assert "set-cookie" not in r.headers


@pytest.mark.parametrize(("method", "path"), [
    ("GET", "/api/sgo/admin/buckets/"),
    ("GET", "/api/sgo/admin/applications/"),
    ("GET", "/api/sgo/admin/applications/1/document/"),
    ("POST", "/api/sgo/admin/applications/1/approve/"),
    ("PATCH", "/api/sgo/admin/states/TX/status/"),
    ("GET", "/api/v1/admin/sgo/buckets"),
    ("GET", "/api/profile/"),
    ("GET", "/api/v1/me"),
    ("POST", "/api/v1/auth/login"),
    ("POST", "/profile/login/"),
    ("POST", "/admin/add_school/"),
    ("GET", "/api/get_states/"),              # not called by any SGO page, so not on the list
    ("POST", "/api/sgo/get_approved_states/"),  # listed for GET only
    ("OPTIONS", "/api/sgo/apply/"),
])
def test_everything_else_is_refused_on_helpstudents(method, path):
    r = admin_on_sgo_site().request(method, path, headers=SGO)
    assert r.status_code == 403
    assert r.json() == {"detail": "Not available on helpstudents.net."}


def test_redirect_stays_on_the_teacher_site():
    """Built from the path alone: a host-looking path can't send visitors elsewhere."""
    from app.hosts import teacher_site_url

    assert teacher_site_url("https://www.helpstudents.net//evil.example/x?a=1") == TEACHER + "//evil.example/x?a=1"
    assert teacher_site_url("https://www.helpstudents.net//evil.example/x?a=1").startswith(TEACHER + "/")


def test_the_proxy_host_header_counts():
    """Behind Azure's proxy the visitor's host arrives in X-Forwarded-Host."""
    r = admin_on_sgo_site().get("/api/sgo/admin/buckets/",
                                headers={"host": "hitheroapp.azurewebsites.net", "x-forwarded-host": "helpstudents.net"})
    assert r.status_code == 403


def test_every_listed_route_exists():
    """The list names real routes, so a renamed route can't leave a stale hole."""
    from tests.test_routes import collect_routes

    real = {tuple(line.split(" ", 1)) for line in collect_routes()}
    assert sorted(SGO_PUBLIC_ROUTES - real) == []


def test_no_admin_or_login_route_is_listed():
    listed = " ".join(path for _, path in SGO_PUBLIC_ROUTES) + " ".join(SGO_PUBLIC_PAGES)
    for word in ("admin", "login", "profile", "validation", "auth", "/me"):
        assert word not in listed


def test_teacher_site_is_unchanged():
    assert helpers.client().get("/pages/sgo_admin.html").status_code == 200
    assert helpers.client().get("/about", headers={"host": "www.helpteachers.net"}).status_code == 200


def test_each_site_has_its_own_robots_txt():
    students = helpers.client().get("/robots.txt", headers={"host": "www.helpstudents.net"}).text
    teachers = helpers.client().get("/robots.txt", headers={"host": "www.helpteachers.net"}).text
    assert "Allow: /" in students
    assert "https://www.helpstudents.net/sitemap.xml" in students
    assert "https://www.helpteachers.net/sitemap.xml" in teachers
    assert "helpstudents" not in teachers


def test_helpstudents_pages_cannot_read_teacher_site_answers():
    """CORS: the teacher site no longer lets helpstudents.net scripts read its answers."""
    r = helpers.client().options("/api/v1/me", headers={
        "origin": "https://www.helpstudents.net", "access-control-request-method": "GET"})
    assert "access-control-allow-origin" not in r.headers


@requires_db
def test_public_sgo_calls_answer_on_helpstudents():
    r = helpers.client().get("/api/sgo/get_approved_states/", headers=SGO)
    assert r.status_code == 200
    assert {"code": "IL", "name": "Illinois"} in r.json()
    assert helpers.client().get("/api/v1/sgo/states", headers=SGO).status_code == 200
    # The apply form reaches its route (and is turned away by its own rules, not the wall).
    r = helpers.client().post("/api/sgo/apply/", headers=SGO, data={})
    assert r.status_code == 422
