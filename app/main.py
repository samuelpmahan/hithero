"""Application entry point: creates the app, adds middleware, mounts static files,
registers the error pages, and plugs in every router."""
import os
from urllib.parse import urlsplit
from contextlib import asynccontextmanager
from functools import lru_cache

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

# config must be imported first: it runs load_dotenv() and checks the required settings
from app import config
from app.database import Base, engine
from app.limiter import limiter
from app import models      # makes sure every core table is defined at startup
from app import sgo_models  # makes sure every SGO table is defined at startup
from app.routers import site, internal, auth, validation, teachers, locations, forum, admin, sgo, sgo_admin, promo

SGO_HOSTS = {"helpstudents.net", "www.helpstudents.net"}


def _request_host(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-host")
    host = forwarded or request.headers.get("host") or ""
    return host.split(",")[0].strip().split(":")[0].lower()


@lru_cache(maxsize=None)
def _sgo_home_page() -> str:
    with open(os.path.join("pages", "sgo_home.html"), "r", encoding="utf-8") as file:
        return file.read()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Creates any missing tables at startup (this used to run at import time inside models.py / sgo_models.py)
    Base.metadata.create_all(bind=engine)
    yield


# The documentation routes are registered inside the constructor, so they must be switched off here.
app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None, lifespan=lifespan)
app.add_middleware(
    SessionMiddleware,
    secret_key=config.SECRET_KEY,
    https_only=True,
    # Lax (the default): the browser won't send the login cookie on POSTs from other websites,
    # which is what stops cross-site request forgery. "none" let any site post as the visitor.
    # The SGO pages on helpstudents.net call the API on their own domain instead (same app).
    same_site="lax",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://www.helpteachers.net",
        "https://helpteachers.net",
        "https://www.helpstudents.net",
        "https://helpstudents.net",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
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
        own_hosts = {_request_host(request), (request.headers.get("host") or "").split(":")[0].lower()}
        foreign_origin = origin is not None and origin not in OUR_ORIGINS and urlsplit(origin).hostname not in own_hosts
        if foreign_origin or request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse(status_code=403, content={"detail": "Cross-site request refused."})
    return await call_next(request)


@app.middleware("http")
async def route_by_host(request: Request, call_next):
    """Serves SGO pages by default when accessed via helpstudents.net."""
    if _request_host(request) in SGO_HOSTS:
        path = request.url.path
        if path == "/":
            return HTMLResponse(content=_sgo_home_page(), status_code=200)
        if path.startswith("/pages/") and not path.startswith("/pages/sgo_"):
            return RedirectResponse(url="/pages/sgo_home.html", status_code=307)
    return await call_next(request)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Basic hardening headers on every response (a route that sets its own value wins)."""
    response = await call_next(request)
    response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    return response


app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Determine the path to the directory
app.mount("/pages", StaticFiles(directory="pages"), name="pages")
app.mount("/static", StaticFiles(directory="static"), name="static")


@lru_cache(maxsize=None)
def _error_page(code: int) -> str:
    """Reads an error page from disk the first time it is needed, then keeps it in memory."""
    with open(os.path.join("pages/", f"{code}.html"), "r", encoding="utf-8") as file:
        return file.read()


# Custom 404 error handler
@app.exception_handler(404)
async def not_found(request: Request, exc: HTTPException):
    return HTMLResponse(content=_error_page(404), status_code=404)

# Custom 403 error handler
@app.exception_handler(403)
async def forbidden(request: Request, exc: HTTPException):
    return HTMLResponse(content=_error_page(403), status_code=403)

# Router order matters: promo holds the catch-all /{token} route, so it MUST stay last.
# (site holds /ads.txt and /sitemap.xml, which the catch-all would otherwise swallow.)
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