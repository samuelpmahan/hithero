"""Shared request helpers: who is logged in (and what they may do), session getters, and the cronjob secret check."""
import logging
import secrets
from dataclasses import dataclass
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import settings
from app.repositories import teachers

logger = logging.getLogger(__name__)

def get_current_id(request: Request):
    return request.session.get("user_id", None)

def get_current_role(request: Request):
    return request.session.get("user_role", None)

def get_current_email(request: Request):
    return request.session.get("user_email", None)

def get_index_cookie(index: str, request: Request):
    return request.session.get(index, None)

def store_my_cookies(request: Request, id: int, db: Session):
    """Put the user's own teacher page in the session (404 if they have none)."""
    teacher = teachers.get_by_user_id(db, id)
    if not teacher:
        raise HTTPException(status_code=404, detail="Your account does not have a database listing")
    request.session["state"] = teacher.state
    request.session["county"] = teacher.county
    request.session["district"] = teacher.district
    request.session["school"] = teacher.school
    request.session["teacher"] = teacher.name

def verify_cronjob_request(request: Request):
    """The cron endpoints need the shared secret in the x-secret-key header."""
    secret = request.headers.get("x-secret-key", "")
    expected = settings.internal_job_secret
    if not expected or not secrets.compare_digest(secret.encode(), expected.encode()):
        raise HTTPException(status_code=403, detail="Forbidden")


# --- Who is calling, and whether they may (BE3-1) ---------------------------
# Login state lives in the signed session cookie set by /profile/login/.
# Routes declare what they need instead of checking role strings:
#
#     user: CurrentUser = Depends(require_login)              # any logged-in user, else 401
#     user: CurrentUser = Depends(require_role("admin"))      # else 403
#     user: CurrentUser = Depends(require_member)             # admin or teacher, else 403
#
# Routes still compare roles where behaviour differs by role (for example a
# teacher may only validate people in their own district).

@dataclass(frozen=True)
class CurrentUser:
    id: int
    email: str
    role: str


def current_user(request: Request) -> CurrentUser | None:
    session = request.session
    if session.get("user_id") is None or not session.get("user_role"):
        return None
    return CurrentUser(id=session["user_id"], email=session.get("user_email"), role=session["user_role"])


def require_login(request: Request) -> CurrentUser:
    user = current_user(request)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="You must be logged in.")
    return user


def require_role(*roles: str):
    def dependency(request: Request) -> CurrentUser:
        user = current_user(request)
        if user is None or user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permission denied.")
        return user

    dependency.__name__ = f"require_role_{'_'.join(roles)}"
    return dependency


require_admin = require_role("admin")
require_member = require_role("admin", "teacher")


# --- Old API paths (S-1) ------------------------------------------------------
old_api_logger = logging.getLogger("app.old_api")


def log_old_api_path(request: Request):
    """Marks a route from before /api/v1. Every call is logged, so we can see
    when the pages have stopped using it; delete the route once the log stays
    empty for two weeks."""
    route = request.scope.get("route")
    old_api_logger.info("Old API path used: %s %s", request.method, route.path if route else request.url.path)


OLD_PATH = Depends(log_old_api_path)
