"""Admin routes: teacher PDF report, deleting any user account, creating admin accounts,
adding schools, and the validation audit log.

Every route needs an admin session; the two account routes also need the
server's admin secret. The work is in services/reports.py and services/accounts.py.
"""
from fastapi import APIRouter, Depends, Form, Header, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import OLD_PATH, CurrentUser, require_admin
from app.limiter import limiter
from app.schemas import Message, NewAdmin, NewSchool, TeacherReportRequest, ValidationAuditEntry
from app.services import accounts, reports, schools, validation

router = APIRouter()

@router.post("/admin/generate_teacher_report/", dependencies=[OLD_PATH])
def generate_teacher_report(state: str = Form(...), county: str = Form(None), district: str = Form(None), school: str = Form(None), caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    pdf = reports.teacher_report_pdf(db, state, county, district, school)
    return StreamingResponse(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=teacher_report.pdf"}
    )

@router.post("/profile/delete/", dependencies=[OLD_PATH])
def admin_delete_user_account(target_email: str = Form(...), admin_secret_input: str = Form(...), user: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    """Delete any user account and its teacher page."""
    accounts.check_admin_secret(admin_secret_input)
    accounts.delete_account(db, target_email)
    return {"message": f"Successfully deleted account and associated data for target user: {target_email}."}

@router.post("/admin/add_school/", dependencies=[OLD_PATH])
def admin_add_school(state: str = Form(...), county: str = Form(...), district: str = Form(...),
                     school_name: str = Form(...), caller: CurrentUser = Depends(require_admin),
                     db: Session = Depends(get_db)):
    """Adds a school to the registration dropdowns."""
    return {"message": schools.add(db, state, county, district, school_name)}

@router.post("/admin/create_admin/", dependencies=[OLD_PATH])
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


# --- /api/v1 (S-1) ---------------------------------------------------------------
PDF_DOWNLOAD = {"Content-Disposition": "attachment; filename=teacher_report.pdf"}


@router.get("/api/v1/admin/validation-log", response_model=list[ValidationAuditEntry])
def v1_validation_log(teachers_only: bool = False, limit: int = 200,
                      caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    """Newest first: who approved, reported, marked or deleted which sign-up.
    teachers_only=true keeps the actions teachers took in their own district."""
    return validation.audit_log(db, limit=max(1, min(limit, 1000)), teachers_only=teachers_only)


@router.post("/api/v1/admin/reports/teacher-list")
def v1_teacher_report(body: TeacherReportRequest, caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    pdf = reports.teacher_report_pdf(db, body.state, body.county, body.district, body.school)
    return StreamingResponse(pdf, media_type="application/pdf", headers=PDF_DOWNLOAD)


@router.post("/api/v1/admin/admins", response_model=Message, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
def v1_create_admin(request: Request, body: NewAdmin, user: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    accounts.check_admin_secret(body.admin_secret)
    accounts.check_new_admin_password(body.password, body.confirm_password)
    accounts.create_admin(db, body.email, body.password)
    return {"message": f"Admin account created successfully for {body.email}."}


@router.post("/api/v1/admin/schools", response_model=Message, status_code=status.HTTP_201_CREATED)
def v1_add_school(body: NewSchool, caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    """Adds a school to the location lists (state, county and district may be new too)."""
    return {"message": schools.add(db, body.state, body.county, body.district, body.school_name)}


@router.delete("/api/v1/admin/users/{email}", response_model=Message)
def v1_delete_user(email: str, x_admin_secret: str = Header(...), user: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    """Delete an account and its teacher page. The admin secret goes in the X-Admin-Secret header."""
    accounts.check_admin_secret(x_admin_secret)
    accounts.delete_account(db, email)
    return {"message": f"Successfully deleted account and associated data for target user: {email}."}
