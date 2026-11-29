"""Shared request helpers: who is logged in (and what they may do), session getters, and the cronjob secret check."""
import logging
from dataclasses import dataclass
from fastapi import HTTPException, Request, status
from sqlalchemy.sql import select
from sqlalchemy.orm import Session

from app.models import TeacherList
from app.config import settings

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
    try:
        query = select(TeacherList).where(TeacherList.regUserID == id)
        result = db.execute(query)
        teacher_data = result.fetchone()
        if teacher_data:
            name, state, county, district, school = teacher_data[0].name, teacher_data[0].state, teacher_data[0].county, teacher_data[0].district, teacher_data[0].school
            request.session["state"] = state
            request.session["county"] = county
            request.session["district"] = district
            request.session["school"] = school
            request.session["teacher"] = name
        else:
            raise HTTPException(status_code=404, detail="Your account does not have a database listing")
    except Exception as e:
        logger.error(f"Internal Server Error: {str(e)}") 
        raise HTTPException(status_code=500, detail="Internal Server Error")

def verify_cronjob_request(request: Request):
    secret = request.headers.get("x-secret-key")
    if not secret or secret != settings.internal_job_secret:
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
