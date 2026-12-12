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
    assert '<meta property="og:title"' in html and "Alice Adams" in html.split("<body")[0]
    assert '<link rel="canonical" href="https://www.helpteachers.net/teacher/alice1234">' in html
    # Owner-only buttons are hidden for visitors and shown to the owner.
    assert re.search(r'id="editButton"[^>]*hidden', html)
    own = helpers.client(ALICE).get("/teacher/alice1234").text
    assert not re.search(r'id="editButton"[^>]*hidden', own)


def test_nav_follows_the_login():
    logged_out = helpers.client().get("/").text
    assert 'href="/login"' in logged_out and "logout()" not in logged_out
    teacher = helpers.client(ALICE).get("/").text
    assert 'href="/account/my-page"' in teacher and "logout()" in teacher and 'href="/admin"' not in teacher
    admin = helpers.client(ADMIN).get("/").text
    assert 'href="/admin"' in admin and 'href="/account/my-page"' not in admin


def test_who_is_logged_in_is_on_the_page():
    """api.js and the page scripts read window.currentUser instead of asking the server."""
    assert "window.currentUser = null;" in helpers.client().get("/forum").text
    # tojson sorts the keys.
    assert 'window.currentUser = {"email": "alice@example.com", "id": 2, "role": "teacher"};' in \
        helpers.client(ALICE).get("/forum").text


def test_partner_link_shows_the_partner_banner():
    r = helpers.client().get("/seattlewolf", follow_redirects=True)
    assert r.url.path == "/" and "1007TheWolf.png" in r.text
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
    assert r.status_code == 404 and r.json() == {"detail": "Not Found"}


# --- Driving clicks: wishlist buttons and the teacher's share kit ---------------------------------

def test_wishlist_button_is_honest_about_amazon():
    """The button names Amazon's disclosure right under it and doesn't hide our site from
    Amazon (Associates rules forbid obscuring where a click came from: no noreferrer)."""
    html = helpers.client().get("/teacher/alice1234").text
    button = re.search(r'<a id="wishlistLink"[^>]*>', html).group(0)
    assert 'rel="noopener"' in button and "noreferrer" not in button
    assert "As an Amazon Associate, Homeroom Heroes earns from qualifying purchases." in html


def test_share_kit_is_for_the_owner_only():
    visitor = helpers.client().get("/teacher/alice1234").text
    assert 'id="share-kit"' not in visitor
    own = helpers.client(ALICE).get("/teacher/alice1234").text
    assert 'id="share-kit"' in own and 'id="welcomeBanner"' not in own
    # The family message links to our page (never Amazon) and asks for nothing in exchange.
    message = re.search(r'<textarea id="familyMessage"[^>]*>(.*?)</textarea>', own, re.S).group(1)
    assert "https://www.helpteachers.net/teacher/alice1234" in message and "amazon" not in message.lower()
    assert 'src="/teacher/alice1234/qr.svg"' in own and 'href="/teacher/alice1234/flyer"' in own
    # Right after creating the page, create.js lands here with ?welcome=1.
    assert 'id="welcomeBanner"' in helpers.client(ALICE).get("/teacher/alice1234?welcome=1").text


def test_qr_code_and_flyer_point_at_the_teacher_page():
    r = helpers.client().get("/teacher/alice1234/qr.svg")
    assert r.status_code == 200 and r.headers["content-type"] == "image/svg+xml"
    assert r.text.startswith("<svg") and "<path" in r.text
    assert helpers.client().get("/teacher/nobody/qr.svg").status_code == 404
    flyer = helpers.client().get("/teacher/alice1234/flyer").text
    assert "Alice Adams" in flyer and 'src="/teacher/alice1234/qr.svg"' in flyer
    assert "https://www.helpteachers.net/teacher/alice1234" in flyer
    # Printed material must not carry a tagged Amazon link.
    assert "tag=h0mer00mher0-20" not in flyer and 'name="robots" content="noindex"' in flyer


def test_teacher_lists_carry_the_wishlist():
    """The search results and the homepage Teacher of the Day card can go straight to the list."""
    cards = helpers.client().get("/api/v1/teachers", params={"state": "Texas"}).json()
    assert cards and all("wishlist_url" in card for card in cards)
    assert helpers.client().get("/api/v1/teachers/featured").status_code == 200   # the seed has one
    assert 'id="featuredWishlist"' in helpers.client().get("/").text


def test_school_page_lists_its_teachers_with_wishlists():
    """/schools/<id>-<name>: found by the id, every teacher there with a wishlist button."""
    html = helpers.client().get("/schools/1-lincoln-elementary").text
    assert re.search(r'<h1[^>]*id="school-name"[^>]*>Lincoln Elementary', html)
    assert 'href="/teacher/alice1234"' in html and 'href="/teacher/bob5678"' in html
    assert "carol42" not in html   # another school
    assert html.count("https://www.amazon.com/hz/wishlist/ls/") == 2
    assert html.count("As an Amazon Associate") == 1   # one disclosure for the whole list
    assert '<link rel="canonical" href="https://www.helpteachers.net/schools/1-lincoln-elementary">' in html
    assert 'name="robots"' not in html


def test_school_links_redirect_to_the_current_name():
    """Only the id matters; any other spelling answers 301 to the one address search engines should keep."""
    for path in ("/schools/1", "/schools/1-old-name", "/schools/1-Lincoln-Elementary"):
        r = helpers.client().get(path, follow_redirects=False)
        assert (r.status_code, r.headers["location"]) == (301, "/schools/1-lincoln-elementary"), path
    for path in ("/schools/999999", "/schools/lincoln", "/schools/99999999999999999999"):
        assert helpers.client().get(path).status_code == 404, path


def test_school_without_teachers_invites_one_and_is_not_indexed():
    html = helpers.client().get("/schools/2-douglas-middle").text
    assert 'id="school-empty"' in html and '<meta name="robots" content="noindex">' in html


def test_teacher_page_links_to_its_school_and_sitemap_lists_schools():
    assert 'href="/schools/1-lincoln-elementary"' in helpers.client().get("/teacher/alice1234").text
    xml = helpers.client().get("/sitemap.xml").text
    assert "<loc>https://www.helpteachers.net/schools/1-lincoln-elementary</loc>" in xml
    assert "<loc>https://www.helpteachers.net/schools/4-alamo-elementary</loc>" in xml
    assert "douglas-middle" not in xml   # no teachers there yet


def test_slug():
    from app.utils import school_path, slug
    assert slug("St. Mary's  School (K-8)") == "st-mary-s-school-k-8"
    assert school_path(7, "!!!") == "/schools/7"
