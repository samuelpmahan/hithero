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


def test_search_box_finds_teachers_by_any_part():
    """A donor types what they know ("adams lincoln"), not the county and district."""
    def names(q):
        r = helpers.client().get("/api/v1/teachers/search", params={"q": q})
        assert r.status_code == 200
        return sorted(card["name"] for card in r.json())

    assert names("adams lincoln") == ["Alice Adams"]          # words in any order, any field
    assert names("LINCOLN") == ["Alice Adams", "Bob Brown"]   # any case
    assert names("alamo") == ["Carol Cruz"]
    assert names("bexar") == ["Carol Cruz"]                   # county
    assert names("%%") == [] and names("_a") == []           # LIKE wildcards are plain text
    assert helpers.client().get("/api/v1/teachers/search", params={"q": "a"}).status_code == 422
    card = helpers.client().get("/api/v1/teachers/search", params={"q": "alice"}).json()[0]
    assert card["url_id"] == "alice1234" and "amazon.com" in card["wishlist_url"]
