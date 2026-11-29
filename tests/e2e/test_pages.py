"""Load every public page in a real browser and report what goes wrong.

Read-only: these tests only open pages, so they are safe to point at the
live site (see conftest.py). A page fails if it causes an error on this
site's side: a 4xx/5xx response from the site, a JavaScript error, or a
console error. Third-party failures (CDNs, ads, analytics) are collected
but don't fail the test, since they depend on the network the test runs on.

KNOWN_ISSUES lists problems already found and not fixed yet, with the
reason. Remove an entry when its fix lands; the test then guards it.
"""
import pytest

KNOWN_ISSUES = {
    # Batch D fixed the rest: pages no longer ask /api/profile/ who is logged
    # in (the server draws the nav), and the promo hero path is corrected.
    # Justin's SGO pages on dev call an /api/sgo/ backend that isn't built yet.
    "HTTP 404: GET /api/sgo/": "SGO API not built yet",
    "Error retrieving SGO state": "SGO pages: same missing /api/sgo/ backend",
}

# The addresses since Batch D (FE3). The old /pages/*.html ones answer 301
# to these; test_old_addresses_redirect checks a few.
PUBLIC_PAGES = [
    "/",
    "/?partner=seattlewolf",
    "/about",
    "/contact",
    "/partners",
    "/terms",
    "/donate",
    "/forum",
    "/login",
    "/register",
    "/forgot-password",
    "/reset-password",
    "/wishlist-setup",
    # SGO pages (Justin's, in progress on dev; not templates yet)
    "/pages/sgo_home.html",
    "/pages/sgo_calculator.html",
    "/pages/sgo_apply.html",
    "/pages/sgo_donate.html",
    "/pages/sgo_success.html",
    "/ads.txt",
    "/sitemap.xml",
]


@pytest.mark.parametrize("path", PUBLIC_PAGES)
def test_public_page_loads_cleanly(page, issues, site_url, path):
    response = page.goto(site_url + path, wait_until="networkidle")
    assert response is not None and response.status < 400, f"{path} answered {response and response.status}"
    assert issues.unexpected(list(KNOWN_ISSUES)) == [], f"Problems on {path}"


@pytest.mark.parametrize("old, new", [
    ("/pages/homepage.html", "/"),
    ("/pages/index.html", "/donate"),
    ("/pages/login.html", "/login"),
    ("/pages/post.html?id=1", "/forum/posts/1"),
])
def test_old_addresses_redirect(page, site_url, old, new):
    page.goto(site_url + old)
    assert page.url == site_url + new


def test_every_page_is_covered():
    """New page templates should be added here or to the logged-in tests."""
    from tests.testenv import ROOT

    logged_in = {"admin", "create", "create_post", "edit_teacher", "update_password", "validation"}
    error_pages = {"403", "404"}
    in_flow_tests = {"post", "teacher"}  # need the seed data, so local only
    path_of = {"homepage": "/", "index": "/donate", "terms_conditions": "/terms", "wishlist_setup": "/wishlist-setup",
               "forgot": "/forgot-password", "reset_password": "/reset-password"}
    templates = {p.stem for p in (ROOT / "app" / "templates" / "pages").glob("*.html")}
    uncovered = {t for t in templates - logged_in - error_pages - in_flow_tests if path_of.get(t, f"/{t}") not in PUBLIC_PAGES}
    assert uncovered == set()
    sgo = {p.name for p in (ROOT / "pages").glob("*.html")} - {"sgo_admin.html"}
    assert {f"/pages/{name}" for name in sgo} <= set(PUBLIC_PAGES)
