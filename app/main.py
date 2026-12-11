"""Application entry point: creates the app, adds middleware, mounts static files,
registers the error pages, and plugs in every router."""
import logging
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

# config must be imported first: it reads every setting and fails fast if one is missing
from app.config import settings
from app.database import SessionLocal, engine
from app.limiter import limiter
from app.sessions import SESSION_MAX_AGE, SessionCheckMiddleware
from app import models
from app.hosts import is_page_visit, is_sgo_site, requested_host, sgo_site_allows, teacher_site_url
from app.services import accounts
from app.dependencies import current_user
from app.routers import site, internal, auth, validation, teachers, locations, forum, admin, sgo, sgo_admin, promo, pages

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Creates any table that doesn't exist yet (password_reset_tokens, on a
    # database that predates it). It never changes a table that exists.
    # This used to run when models.py was imported, so merely importing the
    # app needed a database.
    models.Base.metadata.create_all(bind=engine)
    # argon2 for new passwords only if the password columns can hold it
    # (see passwords.py). Startup is the one place outside a request that
    # needs a session, so it opens its own.
    with SessionLocal() as db:
        accounts.choose_password_scheme(db)
    yield


# The documentation routes are registered inside the constructor, so they are switched off here.
app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None, lifespan=lifespan)
# Starlette runs the last-added middleware first, so SessionCheckMiddleware (added
# first) sees the session SessionMiddleware has already decoded. See sessions.py.
app.add_middleware(SessionCheckMiddleware)
# The login cookie: signed, HttpOnly (Starlette always sets it), Secure, and
# SameSite=Lax (the default), so other websites can't send it on POSTs (CSRF).
app.add_middleware(SessionMiddleware, secret_key=settings.secret_key, https_only=True,
                   same_site="lax", max_age=SESSION_MAX_AGE)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["*"],
)


# Our own sites. A browser sends one of these as Origin on every POST, PATCH and DELETE our pages make.
OUR_ORIGINS = {
    "https://www.helpteachers.net", "https://helpteachers.net",
    "https://www.helpstudents.net", "https://helpstudents.net",
}
STATE_CHANGING = {"POST", "PUT", "PATCH", "DELETE"}


@app.middleware("http")
async def refuse_cross_site_writes(request: Request, call_next):
    """A second lock against cross-site request forgery, behind the SameSite=Lax cookie:
    a request that changes something and was started by another website is refused, even
    if the cookie setting is ever loosened again. Browsers say where a request came from
    (Origin, Sec-Fetch-Site); requests without those headers (cron jobs, curl) are not
    browser requests made on a visitor's behalf, so they pass. tests/test_security_invariants.py"""
    if request.method in STATE_CHANGING:
        origin = request.headers.get("origin")
        own_hosts = {requested_host(request), (request.headers.get("host") or "").split(":")[0].lower()}
        foreign_origin = origin is not None and origin not in OUR_ORIGINS and urlsplit(origin).hostname not in own_hosts
        if foreign_origin or request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse(status_code=403, content={"detail": "Cross-site request refused."})
    return await call_next(request)


@app.middleware("http")
async def route_by_host(request: Request, call_next):
    """helpstudents.net is the public SGO site (Justin, Dec 2026). Its "/" is the
    SGO home page. Anything not on the public list in hosts.py is sent to
    www.helpteachers.net (page visits) or refused (API calls and form posts), so
    logins, admin pages and admin APIs never answer on the SGO domain. Default-deny:
    a new route is teacher-site only until it is added to that list."""
    if is_sgo_site(request):
        method, path = request.method, request.url.path
        if not sgo_site_allows(method, path):
            if is_page_visit(method, path):
                return RedirectResponse(teacher_site_url(str(request.url)), status_code=307)
            return JSONResponse(status_code=403, content={"detail": "Not available on helpstudents.net."})
        if path == "/":
            return FileResponse("pages/sgo_home.html", media_type="text/html")
    return await call_next(request)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Hardening headers on every response (a route that sets its own value wins).
    The first three are Justin's (main, Dec 3); Referrer-Policy keeps the path and
    query string (a password-reset token, for one) out of requests to other sites."""
    response = await call_next(request)
    response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


app.mount("/static", StaticFiles(directory="static"), name="static")
# The pages are templates now (routers/pages.py); pages/ holds only the SGO pages, served by
# routers/pages.py too, so no folder is served as a whole.


def _api_v1(request: Request) -> bool:
    """/api/v1 callers get JSON errors; everything else gets the site's error pages."""
    return request.url.path.startswith("/api/v1/")


def _error_page(request: Request, page: str, status_code: int):
    return pages.render(request, page, current_user(request), status_code=status_code)


# Custom 404 error handler
@app.exception_handler(404)
async def not_found(request: Request, exc: HTTPException):
    if _api_v1(request):
        return JSONResponse(status_code=404, content={"detail": getattr(exc, "detail", "Not Found")})
    return _error_page(request, "404", 404)

# Custom 403 error handler
@app.exception_handler(403)
async def forbidden(request: Request, exc: HTTPException):
    if _api_v1(request):
        return JSONResponse(status_code=403, content={"detail": getattr(exc, "detail", "Forbidden")})
    return _error_page(request, "403", 403)

# The one catch-all. Routes don't wrap their bodies in try/except Exception any
# more: anything unexpected lands here, is logged with the request path and the
# full traceback, and answers a plain 500. HTTPExceptions (400/403/404...) never
# reach this handler, so a route's own 404 stays a 404.
@app.exception_handler(Exception)
async def server_error(request: Request, exc: Exception):
    logger.error(f"Internal Server Error on {request.method} {request.url.path}: {exc!r}", exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": "Internal Server Error"})

# Router order matters: promo holds the catch-all /{token} partner link, so it MUST stay last.
app.include_router(pages.router)
app.include_router(site.router)
app.include_router(internal.router)
app.include_router(auth.router)
app.include_router(validation.router)
app.include_router(teachers.router)
app.include_router(locations.router)
app.include_router(forum.router)
app.include_router(admin.router)
app.include_router(sgo.router)
app.include_router(sgo_admin.router)
app.include_router(promo.router)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)