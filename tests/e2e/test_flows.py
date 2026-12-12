"""Main journeys through the real pages, against the local app.

These log in and rely on the seeded data (tests/seed.py), so they only run
against the local app. Without the built stylesheet the pages use Tailwind
from a CDN; where that can't load, elements marked "hidden" still show, so
checks look at content and classes rather than visibility.
"""
import pytest

from tests.e2e.test_pages import KNOWN_ISSUES
from tests.seed import SEED_PASSWORD

pytestmark = pytest.mark.local_only
KNOWN = list(KNOWN_ISSUES)


def login(page, site_url, email, next_path=None):
    page.goto(site_url + "/login" + (f"?next={next_path}" if next_path else ""), wait_until="networkidle")
    page.fill("#email", email)
    page.fill("#password", SEED_PASSWORD)
    with page.expect_navigation(wait_until="networkidle"):
        page.click("#submitButton")


def test_homepage_shows_teacher_of_the_day(page, issues, site_url):
    page.goto(site_url + "/", wait_until="networkidle")
    # Drawn by the server: there from the first byte, no "Loading...".
    assert "Alice Adams" in page.inner_text("#teacherDay")
    page.get_by_text("Find Random Teacher").click()
    page.wait_for_selector("#randomTeacherInfo h2", state="attached")
    random_teacher = page.inner_text("#randomTeacherInfo h2")
    assert any(n in random_teacher for n in ("Alice Adams", "Bob Brown", "Carol Cruz")), random_teacher
    assert issues.unexpected(KNOWN) == []


def test_find_a_teacher_and_open_their_page(page, issues, site_url):
    page.goto(site_url + "/donate", wait_until="networkidle")
    for select, value in (("#state", "Illinois"), ("#county", "Sangamon"),
                          ("#district", "Springfield District"), ("#school", "Lincoln Elementary")):
        page.wait_for_selector(f"{select} option[value='{value}']", state="attached")
        page.select_option(select, value)
    page.click("#submitButton")
    page.wait_for_selector('#teacherListGrid [data-link="page"]', state="attached")
    names = sorted(page.locator('#teacherListGrid [data-link="page"]').all_inner_texts())
    assert names == ["Alice Adams", "Bob Brown"]
    # Each result can go straight to the teacher's Amazon list.
    wishlists = page.locator('#teacherListGrid [data-link="wishlist"]')
    assert wishlists.count() == 2 and all("amazon.com" in (w.get_attribute("href") or "") for w in wishlists.all())

    with page.expect_navigation(wait_until="networkidle"):
        page.locator('#teacherListGrid [data-link="page"]', has_text="Alice Adams").click()
    assert page.url == site_url + "/teacher/alice1234"
    assert page.inner_text("#teacher-name").strip() == "Alice Adams"
    assert "Lincoln Elementary" in page.inner_text("#school-name")
    assert "I teach 3rd grade." in page.inner_text("#about-me")
    assert "ALICE1234" in (page.get_attribute("#wishlistLink", "href") or "")
    # Logged out: no edit controls.
    assert "hidden" in page.get_attribute("#editButton", "class")
    assert issues.unexpected(KNOWN) == []


def test_teacher_can_edit_only_their_own_page(page, issues, site_url):
    login(page, site_url, "alice@example.com")
    page.goto(site_url + "/teacher/alice1234", wait_until="networkidle")
    assert "hidden" not in page.get_attribute("#editButton", "class")
    page.goto(site_url + "/teacher/bob5678", wait_until="networkidle")
    assert page.inner_text("#teacher-name").strip() == "Bob Brown"
    assert "hidden" in page.get_attribute("#editButton", "class")
    assert issues.unexpected(KNOWN) == []


def test_login_returns_to_the_page_asked_for(page, issues, site_url):
    page.goto(site_url + "/account/edit-page", wait_until="networkidle")
    assert page.url == site_url + "/login?next=/account/edit-page"
    page.fill("#email", "alice@example.com")
    page.fill("#password", SEED_PASSWORD)
    with page.expect_navigation(wait_until="networkidle"):
        page.click("#submitButton")
    assert page.url == site_url + "/account/edit-page"
    # The form is filled with the current page.
    page.wait_for_function("document.querySelector('#teacherName').value !== ''")
    assert page.input_value("#teacherName") == "Alice Adams"
    page.wait_for_function("document.querySelector('#school').value === 'Lincoln Elementary'")
    assert issues.unexpected(KNOWN) == []


def test_teacher_sees_pending_teachers_in_their_district(page, issues, site_url):
    login(page, site_url, "alice@example.com")
    page.goto(site_url + "/validation", wait_until="networkidle")
    page.wait_for_selector("#validationTableBody tr", state="attached")
    text = page.inner_text("#validationTableBody")
    assert "Pat Pending" in text and "pending@example.com" in text
    assert issues.unexpected(KNOWN) == []


def test_teacher_in_another_district_sees_no_pending_teachers(page, issues, site_url):
    login(page, site_url, "carol@example.com")
    page.goto(site_url + "/validation", wait_until="networkidle")
    page.wait_for_function("!document.querySelector('#validationTableBody').innerText.includes('Loading')")
    assert "Pat Pending" not in page.inner_text("#validationTableBody")
    assert issues.unexpected(KNOWN) == []


def test_admin_pages_load(page, issues, site_url):
    login(page, site_url, "admin@example.com")
    for path in ("/validation", "/admin"):
        page.goto(site_url + path, wait_until="networkidle")
        assert page.url == site_url + path, f"{path} redirected to {page.url}"
    page.wait_for_selector("#state option[value='Illinois']", state="attached")
    assert issues.unexpected(KNOWN) == []


@pytest.mark.parametrize("path", ["/account/edit-page", "/account/password", "/forum/new", "/account/new-page"])
def test_logged_in_teacher_pages_load(page, issues, site_url, path):
    login(page, site_url, "alice@example.com")
    page.goto(site_url + path, wait_until="networkidle")
    assert page.url == site_url + path
    assert issues.unexpected(KNOWN) == [], f"Problems on {path}"


def test_forum_list_and_post(page, issues, site_url):
    page.goto(site_url + "/forum", wait_until="networkidle")
    page.wait_for_selector("#posts-container a[href^='/forum/posts/']", state="attached")
    text = page.inner_text("#posts-container")
    assert "Classroom library ideas" in text and "Fundraising tips" in text

    with page.expect_navigation(wait_until="networkidle"):
        page.locator("#posts-container a", has_text="Classroom library ideas").first.click()
    assert page.url == site_url + "/forum/posts/1"
    assert page.title() == "Homeroom Heroes - Classroom library ideas"
    page.wait_for_selector(".comment-content", state="attached")
    comments = page.locator(".comment-content").all_inner_texts()
    assert "Graphic novels!" in comments
    assert "Agreed, they fly off the shelf." in comments
    assert issues.unexpected(KNOWN) == []


def test_partner_link_shows_promo_on_homepage(page, issues, site_url):
    page.goto(site_url + "/seattlewolf", wait_until="networkidle")
    assert page.url == site_url + "/?partner=seattlewolf"
    assert page.get_attribute("#promoHeroImage", "src").endswith("1007TheWolf.png")
    assert issues.unexpected(KNOWN) == []


def test_view_random_teacher_opens_that_teacher(page, issues, site_url):
    """Was a known race (both homepage calls stored "which teacher" in the
    session). The link now names the teacher, so it opens the one shown."""
    page.goto(site_url + "/", wait_until="networkidle")
    page.get_by_text("Find Random Teacher").click()
    page.wait_for_selector("#randomTeacherInfo h2", state="attached")
    shown = page.inner_text("#randomTeacherInfo h2").strip()
    with page.expect_navigation(wait_until="networkidle"):
        page.locator("#randomTeacherInfo a").click()
    assert page.inner_text("#teacher-name").strip() == shown
    assert issues.unexpected(KNOWN) == []


def test_comment_text_stays_text_when_posted_and_edited(page, issues, site_url):
    """Comments are drawn from a <template> with textContent: markup a user types shows
    as typed and creates no elements, also after editing. Writes to the database, so
    the session reseeds it afterwards."""
    from tests import helpers

    helpers.db_dirty = True
    hostile = '<img src=x onerror="window.__xss=1"><b>bold</b>'
    login(page, site_url, "alice@example.com", "/forum/posts/1")
    page.wait_for_selector(".comment-content", state="attached")
    page.fill("#comment-content", hostile)
    page.click("#comment-form button[type=submit]")
    # The server strips tags it doesn't allow (the img); what is left shows as typed.
    page.wait_for_function("[...document.querySelectorAll('.comment-content')].some(e => e.textContent.includes('bold'))")

    card = page.locator(".comment", has_text="bold").first
    card.locator("[data-edit-comment]").click()
    card.locator(".comment-edit textarea").fill(hostile + " edited")
    card.locator(".comment-edit button[type=submit]").click()
    page.wait_for_function("[...document.querySelectorAll('.comment-content')].some(e => e.textContent.endsWith(' edited'))")
    assert page.evaluate("document.querySelectorAll('.comment-content b, .comment-content img').length") == 0
    assert page.evaluate("window.__xss") is None
    assert issues.unexpected(KNOWN) == []


def test_new_teacher_gets_a_share_kit(page, issues, site_url):
    """Right after creating a page (create.js adds ?welcome=1) the owner sees the share kit:
    copy buttons that work, a QR code that loads and a flyer to print."""
    login(page, site_url, "alice@example.com")
    page.goto(site_url + "/teacher/alice1234?welcome=1", wait_until="networkidle")
    assert page.is_visible("#welcomeBanner")
    assert "/teacher/alice1234" in page.input_value("#familyMessage")
    page.click("#share-kit button:has-text('Copy message')")
    page.wait_for_selector("#share-kit button:has-text('Copied!')")
    assert page.evaluate("document.getElementById('shareQr').naturalWidth") > 0
    page.goto(site_url + "/teacher/alice1234/flyer", wait_until="networkidle")
    assert "Alice Adams" in page.inner_text("#flyer")
    assert page.evaluate("document.querySelector('#flyer img').naturalWidth") > 0
    assert issues.unexpected(KNOWN) == []


def test_type_to_find_a_teacher(page, issues, site_url):
    """Typing part of a name or school lists teachers at once, each with its wishlist button."""
    page.goto(site_url + "/donate", wait_until="networkidle")
    page.fill("#teacherSearch", "adams lincoln")
    page.wait_for_selector('#teacherListGrid [data-link="page"]', state="attached")
    assert page.locator('#teacherListGrid [data-link="page"]').all_inner_texts() == ["Alice Adams"]
    assert "Lincoln Elementary" in page.inner_text("#teacherListGrid")
    page.fill("#teacherSearch", "nobody-here")
    page.wait_for_function("!document.getElementById('noTeachersFound').classList.contains('hidden')")
    assert issues.unexpected(KNOWN) == []
