"""Validation routes: approving, listing, deleting, reporting, and marking new users as emailed.

Who may approve whom is decided in services/validation.py.
"""
from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import OLD_PATH, CurrentUser, require_admin, require_member, store_my_cookies
from app.schemas import Message, PendingTeacher
from app.services import validation

router = APIRouter()

# Endpoint to move a user from new_users to registered_users and delete item in new_users
@router.post("/validation/validate_user/{user_email}", dependencies=[OLD_PATH])
def move_user(user_email: str, caller: CurrentUser = Depends(require_member), db: Session = Depends(get_db)):
    validation.validate(db, caller, user_email)
    return {"message": "User validated."}

#gets a list of unverified users to validate based on the role of the user
@router.get("/api/validation_list/", dependencies=[OLD_PATH])
def validation_page(request: Request, caller: CurrentUser = Depends(require_member), db: Session = Depends(get_db)):
    if caller.role == "teacher":
        # Puts the teacher's own district in the session (404 if they have no page yet).
        store_my_cookies(request, caller.id, db)
    session = request.session
    new_users = validation.pending_for(db, caller.role, session.get("state"), session.get("county"), session.get("district"))
    return {"new_users": new_users, "role": caller.role}

# Endpoint to  users
@router.post("/validation/delete_user/{user_email}", dependencies=[OLD_PATH])
def delete_user(user_email: str, caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    validation.delete(db, caller, user_email)
    return {"message": "User deleted successfully."}

# Function to report a user in validation
@router.post("/validation/report_user/{user_email}", dependencies=[OLD_PATH])
def report_user(user_email: str, user: CurrentUser = Depends(require_member), db: Session = Depends(get_db)):
    validation.flag(db, user, user_email, report=1)
    return {"message": "User reported."}

# Endpoint to mark that a new users has been emailed
@router.post("/validation/emailed_user/{user_email}", dependencies=[OLD_PATH])
def emailed_user(user_email: str, user: CurrentUser = Depends(require_member), db: Session = Depends(get_db)):
    validation.flag(db, user, user_email, emailed=1)
    return {"message": "User emailed."}


# --- /api/v1 (S-1) ---------------------------------------------------------------
# Pending teachers are addressed by id, not by email in the URL. A teacher sees
# and acts on people in the district of their own teacher page only.

@router.get("/api/v1/pending-teachers", response_model=list[PendingTeacher])
def list_pending_teachers(caller: CurrentUser = Depends(require_member), db: Session = Depends(get_db)):
    return validation.visible_to(db, caller)


@router.post("/api/v1/pending-teachers/{pending_id}/approve", response_model=Message)
def approve_pending_teacher(pending_id: int, caller: CurrentUser = Depends(require_member), db: Session = Depends(get_db)):
    validation.approve(db, caller, validation.get_pending(db, pending_id))
    return {"message": "User validated."}


@router.post("/api/v1/pending-teachers/{pending_id}/report", response_model=Message)
def report_pending_teacher(pending_id: int, caller: CurrentUser = Depends(require_member), db: Session = Depends(get_db)):
    pending = validation.get_pending(db, pending_id)
    validation.check_can_act_on(db, caller, pending)
    validation.flag(db, caller, pending.email, report=1)
    return {"message": "User reported."}


@router.post("/api/v1/pending-teachers/{pending_id}/mark-emailed", response_model=Message)
def mark_pending_teacher_emailed(pending_id: int, caller: CurrentUser = Depends(require_member), db: Session = Depends(get_db)):
    pending = validation.get_pending(db, pending_id)
    validation.check_can_act_on(db, caller, pending)
    validation.flag(db, caller, pending.email, emailed=1)
    return {"message": "User emailed."}


@router.delete("/api/v1/pending-teachers/{pending_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_pending_teacher(pending_id: int, caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    validation.delete(db, caller, validation.get_pending(db, pending_id).email)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
