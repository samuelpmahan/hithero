"""Tests for the security hotfix. Each one fails on main as of 14b7777 and passes with the fix.

They need no database server: the SGO tests use an in-memory SQLite database.
From the repository root:

    pip install -r requirements.txt -r requirements-dev.txt
    python -m playwright install chromium      # only for the homepage test
    pytest tests/test_hotfix.py -v

"""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import get_db
from app.main import app
from app.models import School
from app.routers import sgo as sgo_router
from app.sgo_models import SgoApplication, SgoDocument, SgoState

ROOT = Path(__file__).resolve().parent.parent

# The lifespan (create_all on the real database) is skipped: the client is not used as a context manager.
client = TestClient(app, base_url="https://www.helpteachers.net")


# --- 1. The login cookie is SameSite=Lax ----------------------------------------------------------

def test_session_cookie_is_samesite_lax():
    """With SameSite=None, other websites could send POSTs with the visitor's login (CSRF).
    /seattlewolf is a partner link: it writes to the session, so the response sets the cookie."""
    response = client.get("/seattlewolf", follow_redirects=False)
    cookie = response.headers["set-cookie"].lower()
    assert "samesite=lax" in cookie
    assert "secure" in cookie
    assert "httponly" in cookie


@pytest.mark.parametrize(("headers", "refused"), [
    ({"origin": "https://evil.example"}, True),
    ({"sec-fetch-site": "cross-site"}, True),
    ({"origin": "https://www.helpteachers.net", "sec-fetch-site": "same-origin"}, False),
    ({"origin": "https://www.helpstudents.net"}, False),
    ({}, False),  # cron jobs and curl send neither header
])
def test_writes_started_by_another_website_are_refused(headers, refused):
    """A second lock behind SameSite=Lax (refuse_cross_site_writes in app/main.py). /seattlewolf
    only answers GET, so a request that gets past the lock is answered 405."""
    response = client.post("/seattlewolf", headers=headers)
    assert response.status_code == (403 if refused else 405)
    if refused:
        assert response.json() == {"detail": "Cross-site request refused."}


def test_sgo_pages_call_the_api_on_their_own_domain():
    """With a Lax cookie, helpstudents.net can't send the helpteachers.net login cookie,
    so the SGO pages must not call https://www.helpteachers.net from helpstudents.net."""
    for page in ("sgo_admin", "sgo_apply", "sgo_donate", "sgo_validation"):
        html = (ROOT / "pages" / f"{page}.html").read_text(encoding="utf-8")
        assert "TEACHER_API_BASE" not in html, page
        assert "helpteachers.net/api" not in html, page
        assert "fetch(`/api/sgo/" in html or "fetch(\"/api/sgo/" in html, page


# --- 2. SGO applications can be submitted ----------------------------------------------------------

@pytest.fixture
def sgo_db(monkeypatch):
    """An in-memory SQLite database with one school in Texas and an active TX bucket.
    The schools table stores full state names, as it does on the live site (see /api/get_states/)."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    for model in (School, SgoState, SgoApplication, SgoDocument):
        model.__table__.create(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        db.add(School(state="Texas", county="BEXAR", district="SAN ANTONIO ISD", school_name="ALAMO ELEMENTARY"))
        db.add(SgoState(code="TX", name="Texas", is_active=True, total_raised=0, total_spent=0))
        db.commit()
    def test_db():
        with Session() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, test_db)
    monkeypatch.setattr(sgo_router, "verify_recaptcha", lambda token: True)
    return Session


def _choices_on_the_form(select_id):
    html = (ROOT / "pages" / "sgo_apply.html").read_text(encoding="utf-8")
    select = html.split(f'id="{select_id}"', 1)[1].split("</select>", 1)[0]
    return [part.split('"', 1)[0] for part in select.split('<option value="')[1:] if not part.startswith('"')]


def _hardware_choices_on_the_form():
    return _choices_on_the_form("hardware_type")


def _apply(hardware_type):
    form = {
        "parent_name": "Pat Parent", "email": "pat@example.com", "phone_number": "555 123 4567",
        "student_name": "Sam Student", "student_grade": "3", "state": "TX", "school": "Alamo Elementary",
        "shipping_street": "1 Main St", "shipping_city": "San Antonio", "shipping_zip": "78201",
        "household_size": "3", "annual_income": "30000", "hardware_type": hardware_type,
        "recaptcha_response": "test",
    }
    proof = {"verification_doc": ("proof.pdf", b"%PDF-1.4 test", "application/pdf")}
    return client.post("/api/sgo/apply/", data=form, files=proof)


def test_every_hardware_choice_on_the_form_is_accepted(sgo_db):
    """The form's choices changed on Dec 5 (Laptop, Tablet, Calculator) and the server's list didn't."""
    choices = _hardware_choices_on_the_form()
    assert choices, "no <option> values found on sgo_apply.html"
    for choice in choices:
        with sgo_db() as db:  # one application per student is allowed, so start each choice clean
            db.query(SgoDocument).delete()
            db.query(SgoApplication).delete()
            db.commit()
        response = _apply(choice)
        assert response.status_code == 200, (choice, response.json())


@pytest.mark.parametrize(("select_id", "enum_name"), [("hardware_type", "HardwareType"), ("student_grade", "K12Grade")])
def test_form_choices_and_server_enum_are_the_same_list(select_id, enum_name):
    """Both directions: no option the server would refuse, and no allowed value missing from
    the form. Changing either one alone fails here, before it can reach the live site."""
    from app.services import sgo as rules

    assert _choices_on_the_form(select_id) == [member.value for member in getattr(rules, enum_name)]


def test_school_check_matches_the_full_state_name(sgo_db):
    """The form sends the state code (TX) but the schools table says "Texas"."""
    response = _apply(_hardware_choices_on_the_form()[0])
    assert response.status_code == 200, response.json()
    with sgo_db() as db:
        saved = db.query(SgoApplication).one()
        assert saved.state_code == "TX"
        assert saved.school_name == "ALAMO ELEMENTARY"


# --- 3. The homepage shows teacher names as text, never as HTML -----------------------------------

def test_escape_html_is_defined_once_and_loaded_where_used():
    """Sam, Dec 2026: no copy-pasted helpers. escapeHtml lives only in static/js/common.js
    (six pages had their own copy); a page that calls it must load that file."""
    import re

    defines = re.compile(r"function\s+escapeHtml\s*\(|escapeHtml\s*=")
    files = (sorted((ROOT / "pages").glob("*.html")) + sorted((ROOT / "app" / "templates").rglob("*.html"))
             + sorted((ROOT / "static").rglob("*.js")))
    owners = [str(p.relative_to(ROOT)) for p in files if defines.search(p.read_text(encoding="utf-8"))]
    assert owners == ["static/js/common.js"]
    not_loading = [p.name for p in sorted((ROOT / "pages").glob("*.html"))
                   if "escapeHtml(" in (t := p.read_text(encoding="utf-8"))
                   and '<script src="/static/js/common.js"></script>' not in t]
    assert not_loading == []


HOSTILE_TEACHER = {
    "name": '<img src=x onerror="window.__xss=1">',
    "school": "<b>Bold School</b>",
    "county": "<i>County</i>",
    "state": "Texas",
    "image_data": None,
}


def _homepage_html(monkeypatch):
    """The homepage as the server draws it, with the hostile teacher as Teacher of the Day."""
    from types import SimpleNamespace

    from app.database import get_db
    from app.routers import pages

    featured = SimpleNamespace(url_id="x1", image_data=None, **{k: v for k, v in HOSTILE_TEACHER.items() if k != "image_data"})
    monkeypatch.setattr(pages.teachers, "latest_teacher_of_the_day", lambda db: featured)
    app.dependency_overrides[get_db] = lambda: None
    try:
        return client.get("/").text
    finally:
        app.dependency_overrides.pop(get_db)


@pytest.mark.parametrize(("box", "loader"), [
    ("#randomTeacherInfo", "randomTeacher()"),   # filled by static/js/pages/homepage.js
    ("#teacherDay", None),                       # drawn by the server (Jinja escapes it)
])
def test_homepage_boxes_show_teacher_fields_as_text(box, loader, monkeypatch):
    """A teacher picks their own name and school. Inserted as HTML, a name like the one above
    runs script for every homepage visitor. This loads the real page in Chromium with the API
    answered by the test, so no server or database is needed."""
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    page_html = _homepage_html(monkeypatch)

    def answer(route):
        url = route.request.url
        if url == "https://test.invalid/":
            return route.fulfill(status=200, content_type="text/html", body=page_html)
        if url.startswith("https://test.invalid/static/js/"):
            path = ROOT / url.removeprefix("https://test.invalid/").split("?")[0]
            return route.fulfill(status=200, content_type="text/javascript", body=path.read_text(encoding="utf-8"))
        if url.startswith("https://test.invalid/api/v1/teachers/random"):
            return route.fulfill(status=200, content_type="application/json",
                                 body=json.dumps({**HOSTILE_TEACHER, "url_id": "x1"}))
        if url.startswith("https://test.invalid/api/"):
            return route.fulfill(status=404, content_type="application/json", body="{}")
        return route.fulfill(status=404, body="")  # images, ads, CDNs: not needed

    def render():
        with sync_playwright() as p:
            try:
                # PLAYWRIGHT_CHROMIUM_EXECUTABLE: optional, to use a Chromium that is already installed
                browser = p.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE") or None)
            except Exception as e:  # browser not installed
                pytest.skip(f"Chromium not available ({e}); run: python -m playwright install chromium")
            page = browser.new_page()
            page.route("**/*", answer)
            page.goto("https://test.invalid/")
            if loader:
                page.wait_for_function("typeof randomTeacher === 'function'")
                page.evaluate(loader)
            page.wait_for_function(f"document.querySelector('{box}').innerText.includes('Bold School')")
            seen = (page.inner_text(box), page.inner_html(box),
                    page.evaluate(f"document.querySelectorAll('{box} b, {box} i, {box} .teacher-details img').length"))
            browser.close()
            return seen

    # Own thread: after the browser tests in tests/e2e, pytest-playwright keeps an event loop
    # running on the main thread, and Playwright's sync API refuses to start inside one.
    with ThreadPoolExecutor(max_workers=1) as pool:
        text, html, injected = pool.submit(render).result()

    assert HOSTILE_TEACHER["name"] in text   # shown to the visitor as typed
    assert "&lt;b&gt;Bold School&lt;/b&gt;" in html
    assert injected == 0                     # no element was created from the teacher's text


# --- 4. Wishlist links must point at Amazon -------------------------------------------------------

@pytest.mark.parametrize(("link", "saved"), [
    ("https://www.amazon.com/hz/wishlist/ls/ABC123?ref_=wl_share",
     "https://www.amazon.com/hz/wishlist/ls/ABC123?ref_=wl_share&tag=h0mer00mher0-20"),
    ("  https://www.amazon.com/hz/wishlist/ls/ABC123  ",
     "https://www.amazon.com/hz/wishlist/ls/ABC123?tag=h0mer00mher0-20"),
    ("https://a.co/d/abc123", "https://a.co/d/abc123?tag=h0mer00mher0-20"),
])
def test_amazon_wishlist_links_are_saved_with_the_tag(link, saved):
    from app.services.profiles import wishlist_link
    assert wishlist_link(link) == saved


@pytest.mark.parametrize("link", [
    "https://evil.example/amazon.com",          # another site
    "https://amazon.com.evil.example/list",     # looks like Amazon, isn't
    "https://www.amazon.com@evil.example/",     # user-info trick: the real host is evil.example
    "https://notamazon.com/hz/wishlist/ls/1",
    "https://www.amazon.com:8443/hz/wishlist/ls/1",
    "javascript:alert(1)//www.amazon.com",
    "www.amazon.com/hz/wishlist/ls/1",          # no scheme
    "https://www.amazon.com/hz/wishlist/dl/invite/Xy12AbC?ref_=wl_share",   # lets visitors edit the list
    "https://www.amazon.com/hz/wishlist/collab/invite?token=Xy12AbC",
])
def test_links_that_are_not_amazon_are_refused(link):
    from app.services.errors import Invalid
    from app.services.profiles import wishlist_link
    with pytest.raises(Invalid):
        wishlist_link(link)


def test_both_wishlist_routes_use_the_amazon_check():
    """Every way a wishlist gets saved goes through profiles.wishlist_link."""
    source = (ROOT / "app/services/profiles.py").read_text()
    assert source.count("wishlist_link(wishlist)") == 2
    assert source.count('wishlist_link(changes.pop("wishlist"))') == 1
