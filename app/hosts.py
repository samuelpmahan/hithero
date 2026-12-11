"""Which site a request is for, and what helpstudents.net may reach. One app
serves both domains today:

- www.helpteachers.net (and helpteachers.net): the teacher site. Everything.
- www.helpstudents.net (and helpstudents.net): the public SGO site. Only the
  routes in SGO_PUBLIC below. Anything else is a page visit (GET/HEAD outside
  /api/), which is sent to the same address on www.helpteachers.net, or is
  refused with 403.

The list is default-deny: a new route is NOT reachable on helpstudents.net
until it is added here, so a teacher or admin route can't leak onto the SGO
domain by accident. Logins, admin pages and admin APIs are teacher-site only.
(Plan: the SGO becomes its own organisation with its own app and database on
helpstudents.net; see app/sgo_info.txt. Until then this is the wall.)
"""
from urllib.parse import urlsplit

from fastapi import Request

SGO_HOSTS = {"helpstudents.net", "www.helpstudents.net"}
TEACHER_SITE = "https://www.helpteachers.net"
SGO_SITE = "https://www.helpstudents.net"

# Public SGO pages (served from pages/) and the API calls they make.
SGO_PUBLIC_PAGES = {
    "/",  # the SGO home page on this domain (see main.route_by_host)
    "/pages/sgo_home.html",
    "/pages/sgo_apply.html",
    "/pages/sgo_donate.html",
    "/pages/sgo_calculator.html",
    "/pages/sgo_success.html",
}
SGO_PUBLIC_PREFIXES = ("/static/",)  # styles, images, favicon: all public anyway
SGO_PUBLIC_ROUTES = {
    ("GET", "/api/sgo/get_approved_states/"),
    ("POST", "/api/sgo/apply/"),
    ("GET", "/api/v1/sgo/states"),
    ("POST", "/api/v1/sgo/applications"),
    ("GET", "/sitemap.xml"),  # answers sitemap_students.xml on this domain
    ("GET", "/ads.txt"),
    ("GET", "/robots.txt"),
    # sgo_donate.html / sgo_success.html also call /api/sgo/create_checkout_session/
    # and /api/sgo/receipt/: add them here when the Stripe routes are built.
}


def requested_host(request: Request) -> str:
    """The host the visitor asked for, lower-cased, without the port. Behind
    Azure's proxy the original host is in X-Forwarded-Host."""
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
    return host.split(",")[0].strip().split(":")[0].lower()


def is_sgo_site(request: Request) -> bool:
    return requested_host(request) in SGO_HOSTS


def sgo_site_allows(method: str, path: str) -> bool:
    method = "GET" if method == "HEAD" else method
    if path.startswith(SGO_PUBLIC_PREFIXES):
        return method == "GET"
    if path in SGO_PUBLIC_PAGES:
        return method == "GET"
    return (method, path) in SGO_PUBLIC_ROUTES


def is_page_visit(method: str, path: str) -> bool:
    """A browser opening an address (safe to redirect), not a script calling the API."""
    return method in ("GET", "HEAD") and not path.startswith("/api/")


def teacher_site_url(url: str) -> str:
    """The same path and query on www.helpteachers.net. Built from the path only,
    so the redirect can never point anywhere else."""
    parts = urlsplit(url)
    return TEACHER_SITE + parts.path + (f"?{parts.query}" if parts.query else "")
