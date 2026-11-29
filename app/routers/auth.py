"""Account routes: registration, login/logout, session info, and password changes/resets.

The account rules (duplicate checks, hashing, reset tokens) live in services/accounts.py.
"""
import logging
import time

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_email, get_current_id, get_current_role
from app.limiter import limiter
from app.services import accounts
from app.utils import verify_recaptcha

logger = logging.getLogger(__name__)
router = APIRouter()

###api used to register a new user (and only a new user) into the new_user list
@router.post("/profile/register/")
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
@router.post("/profile/login/")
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
@router.post("/profile/logout/")
def logout_user(request: Request):
    if "user_id" in request.session:
        del request.session["user_id"]
        del request.session["user_role"]
        del request.session["user_email"]
    return RedirectResponse(url="/", status_code=303)

###api gets the current session info of the logged in user
@router.get("/api/profile/")
def get_user_profile(email: str = Depends(get_current_email), role: str = Depends(get_current_role), id: str = Depends(get_current_id)):
    if not email:
        raise HTTPException(status_code=404, detail="No user logged in.")
    return JSONResponse(content={"user_id": id, "user_role": role, "user_email": email})

##api lets the logged in user update their password
@router.post("/profile/update_password/")
def update_password(request: Request, id: int = Depends(get_current_id), old_password: str = Form(...), new_password: str = Form(...), new_password_confirmed: str = Form(...), db: Session = Depends(get_db)):
    if new_password != new_password_confirmed:
        return {"message": "New passwords do not match."}
    if not accounts.change_password(db, id, old_password, new_password):
        return {"message": "Invalid old password"}
    return {"status": "success", "message": "Password updated successfully"}

@router.post("/profile/forgot_password/")
@limiter.limit("5/minute")
def forgot_password(request: Request, email: str = Form(...), db: Session = Depends(get_db)):
    if not accounts.request_password_reset(db, email):
        time.sleep(1)  # unknown address: take about as long, answer the same
    return JSONResponse(content={"message": "If an account exists, a reset link will be sent to your email."})

@router.post("/profile/reset_password/")
def reset_password(token: str = Form(...), new_password: str = Form(...), confirm_password: str = Form(...), db: Session = Depends(get_db)):
    accounts.reset_password(db, token, new_password, confirm_password)
    return JSONResponse(content={"message": "Password reset successfully. You can now log in."})
