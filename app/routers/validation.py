"""Validation routes: approving, listing, deleting, reporting, and marking new users as emailed.

Who may approve whom is decided in services/validation.py.
"""
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, require_admin, require_member, store_my_cookies
from app.services import validation

router = APIRouter()

# Endpoint to move a user from new_users to registered_users and delete item in new_users
@router.post("/validation/validate_user/{user_email}")
def move_user(user_email: str, caller: CurrentUser = Depends(require_member), db: Session = Depends(get_db)):
    validation.validate(db, caller, user_email)
    return {"message": "User validated."}

#gets a list of unverified users to validate based on the role of the user
@router.get("/api/validation_list/")
def validation_page(request: Request, caller: CurrentUser = Depends(require_member), db: Session = Depends(get_db)):
    if caller.role == "teacher":
        # Puts the teacher's own district in the session (404 if they have no page yet).
        store_my_cookies(request, caller.id, db)
    session = request.session
    new_users = validation.pending_for(db, caller.role, session.get("state"), session.get("county"), session.get("district"))
    return {"new_users": new_users, "role": caller.role}

# Endpoint to  users
@router.post("/validation/delete_user/{user_email}")
def delete_user(user_email: str, caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    validation.delete(db, user_email)
    return {"message": "User deleted successfully."}

# Function to report a user in validation
@router.post("/validation/report_user/{user_email}")
def report_user(user_email: str, user: CurrentUser = Depends(require_member), db: Session = Depends(get_db)):
    validation.flag(db, user_email, report=1)
    return {"message": "User reported."}

# Endpoint to mark that a new users has been emailed
@router.post("/validation/emailed_user/{user_email}")
def emailed_user(user_email: str, user: CurrentUser = Depends(require_member), db: Session = Depends(get_db)):
    validation.flag(db, user_email, emailed=1)
    return {"message": "User emailed."}
