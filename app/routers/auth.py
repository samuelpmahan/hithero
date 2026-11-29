"""Account routes: registration, login/logout, session info, and password changes/resets.

The account rules (duplicate checks, hashing, reset tokens) live in services/accounts.py.
"""
import logging
import time

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import OLD_PATH, CurrentUser, get_current_email, get_current_id, get_current_role, require_login
from app.limiter import limiter
from app.schemas import Login, LoginResult, Me, Message, PasswordChange, PasswordResetConfirm, PasswordResetRequest, Registration
from app.services import accounts
from app.utils import verify_recaptcha

logger = logging.getLogger(__name__)
router = APIRouter()

###api used to register a new user (and only a new user) into the new_user list
@router.post("/profile/register/", dependencies=[OLD_PATH])
@limiter.limit("5/minute")
def register_user(request: Request, name: str = Form(...), email: str = Form(...), phone_number: str = Form(...), password: str = Form(...), confirm_password: str = Form(...), state: str = Form(...),county: str = Form(...),district: str = Form(...), school: str = Form(...), recaptcha_response: str = Form(...), db: Session = Depends(get_db)):
    if not verify_recaptcha(recaptcha_response):
        raise HTTPException(status_code=400, detail="reCAPTCHA verification failed. Please try again.")
    # Kept on purpose: the register page shows this message rather than an error page.
    try:
        message = accounts.register(db, name=name, email=email, phone_number=phone_number, password=password,
                                    confirm_password=confirm_password, state=state, county=county, district=district, school=school)
    except Exception:
        logger.exception("Registration failed")
        return {"message": "Registration unsuccessful. Please try again later."}
    return {"message": message}

###api used to create cookie based session via authentication with registered_user table
@router.post("/profile/login/", dependencies=[OLD_PATH])
@limiter.limit("5/minute")
def login_user(request: Request, email: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    user = accounts.authenticate(db, email, password)
    if not user:
        return JSONResponse(content={"message": "Invalid login credentials."})
    request.session["user_email"] = email
    request.session["user_role"] = user.role
    request.session["user_id"] = user.id
    return JSONResponse(content={"message": "Login successful as " + user.role, "createCount": user.createCount, "role": user.role})

##end cookie session
@router.post("/profile/logout/", dependencies=[OLD_PATH])
def logout_user(request: Request):
    if "user_id" in request.session:
        del request.session["user_id"]
        del request.session["user_role"]
        del request.session["user_email"]
    return RedirectResponse(url="/", status_code=303)

###api gets the current session info of the logged in user
@router.get("/api/profile/", dependencies=[OLD_PATH])
def get_user_profile(email: str = Depends(get_current_email), role: str = Depends(get_current_role), id: str = Depends(get_current_id)):
    if not email:
        raise HTTPException(status_code=404, detail="No user logged in.")
    return JSONResponse(content={"user_id": id, "user_role": role, "user_email": email})

##api lets the logged in user update their password
@router.post("/profile/update_password/", dependencies=[OLD_PATH])
def update_password(request: Request, id: int = Depends(get_current_id), old_password: str = Form(...), new_password: str = Form(...), new_password_confirmed: str = Form(...), db: Session = Depends(get_db)):
    if new_password != new_password_confirmed:
        return {"message": "New passwords do not match."}
    if not accounts.change_password(db, id, old_password, new_password):
        return {"message": "Invalid old password"}
    return {"status": "success", "message": "Password updated successfully"}

@router.post("/profile/forgot_password/", dependencies=[OLD_PATH])
@limiter.limit("5/minute")
def forgot_password(request: Request, email: str = Form(...), db: Session = Depends(get_db)):
    if not accounts.request_password_reset(db, email):
        time.sleep(1)  # unknown address: take about as long, answer the same
    return JSONResponse(content={"message": "If an account exists, a reset link will be sent to your email."})

@router.post("/profile/reset_password/", dependencies=[OLD_PATH])
def reset_password(token: str = Form(...), new_password: str = Form(...), confirm_password: str = Form(...), db: Session = Depends(get_db)):
    accounts.reset_password(db, token, new_password, confirm_password)
    return JSONResponse(content={"message": "Password reset successfully. You can now log in."})


# --- /api/v1 (S-1) ---------------------------------------------------------------

def _start_session(request: Request, user) -> None:
    request.session["user_email"] = user.email
    request.session["user_role"] = user.role
    request.session["user_id"] = user.id


@router.post("/api/v1/auth/register", response_model=Message)
@limiter.limit("5/minute")
def register(request: Request, body: Registration, db: Session = Depends(get_db)):
    """Queue a new teacher for validation. Duplicates and mismatched passwords answer 200 with a message the page shows."""
    if not verify_recaptcha(body.recaptcha_response):
        raise HTTPException(status_code=400, detail="reCAPTCHA verification failed. Please try again.")
    return {"message": accounts.register(db, **body.model_dump(exclude={"recaptcha_response"}))}


@router.post("/api/v1/auth/login", response_model=LoginResult)
@limiter.limit("5/minute")
def login(request: Request, body: Login, db: Session = Depends(get_db)):
    """401 for wrong credentials."""
    user = accounts.authenticate(db, body.email, body.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid login credentials.")
    _start_session(request, user)
    return {"message": "Login successful as " + user.role, "role": user.role, "createCount": user.createCount}


@router.post("/api/v1/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request):
    request.session.clear()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/api/v1/auth/password-reset", response_model=Message)
@limiter.limit("5/minute")
def request_password_reset(request: Request, body: PasswordResetRequest, db: Session = Depends(get_db)):
    """Same answer whether or not the address has an account."""
    if not accounts.request_password_reset(db, body.email):
        time.sleep(1)
    return {"message": "If an account exists, a reset link will be sent to your email."}


@router.post("/api/v1/auth/password-reset/confirm", response_model=Message)
def confirm_password_reset(body: PasswordResetConfirm, db: Session = Depends(get_db)):
    accounts.reset_password(db, body.token, body.new_password, body.confirm_password)
    return {"message": "Password reset successfully. You can now log in."}


@router.get("/api/v1/me", response_model=Me)
def me(user: CurrentUser = Depends(require_login)):
    """Who is logged in; 401 if nobody."""
    return {"user_id": user.id, "role": user.role, "email": user.email}


@router.put("/api/v1/me/password", response_model=Message)
def change_password(body: PasswordChange, user: CurrentUser = Depends(require_login), db: Session = Depends(get_db)):
    if body.new_password != body.new_password_confirmed:
        raise HTTPException(status_code=400, detail="New passwords do not match.")
    if not accounts.change_password(db, user.id, body.old_password, body.new_password):
        raise HTTPException(status_code=400, detail="Invalid old password")
    return {"message": "Password updated successfully"}
