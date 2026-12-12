"""FE3: the pages drawn by the server. Status codes and redirects for every
page are in the golden files; these check what a visitor (or a search
engine reading View Source) actually sees."""
import re

from tests import helpers
from tests.helpers import ADMIN, ALICE, requires_db

pytestmark = requires_db


def test_teacher_page_is_in_the_html():
    """FE3-2: no JavaScript needed to see who the page is for, so shared links get a preview."""
    html = helpers.client().get("/teacher/alice1234").text
    assert re.search(r'<h1[^>]*id="teacher-name"[^>]*>\s*Alice Adams', html)
    assert '<meta property="og:title"' in html
    assert "Alice Adams" in html.split("<body")[0]
    assert '<link rel="canonical" href="https://www.helpteachers.net/teacher/alice1234">' in html
    # Owner-only buttons are hidden for visitors and shown to the owner.
    assert re.search(r'id="editButton"[^>]*hidden', html)
    own = helpers.client(ALICE).get("/teacher/alice1234").text
    assert not re.search(r'id="editButton"[^>]*hidden', own)


def test_nav_follows_the_login():
    logged_out = helpers.client().get("/").text
    assert 'href="/login"' in logged_out
    assert "logout()" not in logged_out
    teacher = helpers.client(ALICE).get("/").text
    assert 'href="/account/my-page"' in teacher
    assert "logout()" in teacher
    assert 'href="/admin"' not in teacher
    admin = helpers.client(ADMIN).get("/").text
    assert 'href="/admin"' in admin
    assert 'href="/account/my-page"' not in admin


def test_who_is_logged_in_is_on_the_page():
    """api.js and the page scripts read window.currentUser instead of asking the server."""
    assert "window.currentUser = null;" in helpers.client().get("/forum").text
    # tojson sorts the keys.
    assert 'window.currentUser = {"email": "alice@example.com", "id": 2, "role": "teacher"};' in \
        helpers.client(ALICE).get("/forum").text


def test_partner_link_shows_the_partner_banner():
    r = helpers.client().get("/seattlewolf", follow_redirects=True)
    assert r.url.path == "/"
    assert "1007TheWolf.png" in r.text
    assert "1007TheWolf.png" not in helpers.client().get("/").text


def test_reset_page_is_not_indexed():
    assert '<meta name="robots" content="noindex">' in helpers.client().get("/reset-password?token=x").text
    assert 'name="robots"' not in helpers.client().get("/about").text


def test_sitemap_lists_every_teacher_page():
    """S-2: built from the database."""
    xml = helpers.client().get("/sitemap.xml").text
    for url_id in ("alice1234", "bob5678"):
        assert f"<loc>https://www.helpteachers.net/teacher/{url_id}</loc>" in xml
    assert "<loc>https://www.helpteachers.net/donate</loc>" in xml
    assert "/pages/" not in xml


def test_error_pages():
    assert "404" in helpers.client().get("/no-such-page").text
    r = helpers.client().get("/api/v1/no-such-thing")
    assert r.status_code == 404
    assert r.json() == {"detail": "Not Found"}
