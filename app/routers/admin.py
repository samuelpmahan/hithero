"""Admin routes: teacher PDF report, deleting any user account, and creating admin accounts.

Every route needs an admin session; the two account routes also need the
server's admin secret. The work is in services/reports.py and services/accounts.py.
"""
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, require_admin
from app.limiter import limiter
from app.services import accounts, reports

router = APIRouter()

@router.post("/admin/generate_teacher_report/")
def generate_teacher_report(state: str = Form(...), county: str = Form(None), district: str = Form(None), school: str = Form(None), caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    pdf = reports.teacher_report_pdf(db, state, county, district, school)
    return StreamingResponse(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=teacher_report.pdf"}
    )

@router.post("/profile/delete/")
def admin_delete_user_account(target_email: str = Form(...), admin_secret_input: str = Form(...), user: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    """Delete any user account and its teacher page."""
    accounts.check_admin_secret(admin_secret_input)
    accounts.delete_account(db, target_email)
    return {"message": f"Successfully deleted account and associated data for target user: {target_email}."}

@router.post("/admin/create_admin/")
@limiter.limit("5/minute")
def create_admin_account(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...),
    admin_secret_input: str = Form(...),
    user: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)
):
    """Create a new admin account directly in registered_users."""
    accounts.check_admin_secret(admin_secret_input)
    accounts.check_new_admin_password(password, confirm_password)
    accounts.create_admin(db, email, password)
    return {"message": f"Admin account created successfully for {email}."}
