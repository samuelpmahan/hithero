"""Public SGO routes: the approved-state list and the student technology application."""
import logging

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from sqlalchemy import func, select

from app.database import SessionLocal
from app.limiter import limiter
from app.models import School
from app.services import sgo as rules
from app.sgo_models import SgoApplication, SgoDocument, SgoState
from app.utils import verify_recaptcha

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/api/sgo/get_approved_states/")
def get_approved_states():
    """States with an active SGO bucket, for the donate and apply dropdowns."""
    db = SessionLocal()
    try:
        rows = db.execute(
            select(SgoState.code, SgoState.name)
            .where(SgoState.is_active == True)  # noqa: E712
            .order_by(SgoState.name)
        ).all()
        return [{"code": code, "name": name} for code, name in rows]
    finally:
        db.close()


@router.post("/api/sgo/apply/")
@limiter.limit("5/minute")
def apply_for_tech(
    request: Request,
    parent_name: str = Form(...),
    email: str = Form(...),
    phone_number: str = Form(...),
    student_name: str = Form(...),
    student_grade: str = Form(...),
    state: str = Form(...),
    school: str = Form(...),
    shipping_street: str = Form(...),
    shipping_city: str = Form(...),
    shipping_zip: str = Form(...),
    household_size: int = Form(...),
    annual_income: float = Form(...),
    hardware_type: str = Form(...),
    verification_doc: UploadFile = File(...),
    recaptcha_response: str = Form(...),
):
    # NOTE: errors here use status 400 (not 404/403) so the page always receives JSON with a "detail".
    if not verify_recaptcha(recaptcha_response):
        raise HTTPException(status_code=400, detail="Invalid reCAPTCHA. Please try again.")

    # ---- clean and validate everything before touching the database ----
    try:
        parent = rules.clean_name(parent_name, "Parent/guardian name")
        student = rules.clean_name(student_name, "Student name")
        email_clean = rules.clean_email(email)
        phone = rules.clean_phone(phone_number)
        street = rules.clean_address(shipping_street, "Street address", 150)
        city = rules.clean_address(shipping_city, "City", 80)
        zip_code = rules.clean_zip(shipping_zip)
        income = rules.to_money(annual_income, "Annual income", rules.MAX_ANNUAL_INCOME)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if student_grade not in rules.GRADES:
        raise HTTPException(status_code=400, detail="Please choose a valid grade.")
    if hardware_type not in rules.HARDWARE_TYPES:
        raise HTTPException(status_code=400, detail="Please choose the equipment you need.")
    if not 1 <= household_size <= rules.MAX_HOUSEHOLD_SIZE:
        raise HTTPException(status_code=400, detail="Please choose a valid household size.")

    state_code = state.strip().upper()
    school_clean = " ".join(school.strip().split())
    if not school_clean:
        raise HTTPException(status_code=400, detail="Please enter a school name.")

    # ---- the proof-of-income file ----
    data = verification_doc.file.read(rules.MAX_PROOF_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="Please attach your proof of income.")
    if len(data) > rules.MAX_PROOF_BYTES:
        raise HTTPException(status_code=400, detail="The proof of income file is too large (5 MB maximum).")
    content_type = rules.sniff_document_type(data)
    if content_type is None:
        raise HTTPException(status_code=400, detail="Proof of income must be a PDF, PNG, or JPG file.")
    filename = rules.safe_filename(verification_doc.filename, content_type)

    db = SessionLocal()
    try:
        active_state = db.execute(
            select(SgoState.code, SgoState.name).where((SgoState.code == state_code) & (SgoState.is_active == True))  # noqa: E712
        ).first()
        if not active_state:
            raise HTTPException(status_code=400, detail="That state is not currently participating in the SGO program.")

        school_match = db.execute(
            select(School.school_name).where(
                # The schools table stores full state names ("Washington"), not codes ("WA"); comparing
                # against the code alone matched nothing. Either spelling is accepted.
                func.lower(School.state).in_([state_code.lower(), active_state.name.strip().lower()])
                & (func.lower(School.school_name) == school_clean.lower())
            ).limit(1)
        ).first()
        if not school_match:
            raise HTTPException(status_code=400, detail="Please enter a valid school name in the selected state.")
        school_clean = school_match[0]  # canonical spelling from the School table

        duplicate = db.execute(
            select(SgoApplication.id).where(
                (SgoApplication.email == email_clean)
                & (func.lower(SgoApplication.student_name) == student.lower())
                & (SgoApplication.status.in_([rules.STATUS_PENDING, rules.STATUS_APPROVED]))
            ).limit(1)
        ).first()
        if duplicate:
            raise HTTPException(status_code=400, detail="An application for this student is already on file.")

        application = SgoApplication(
            status=rules.STATUS_PENDING,
            parent_name=parent, email=email_clean, phone_number=phone,
            student_name=student, student_grade=student_grade,
            state_code=state_code, school_name=school_clean,
            shipping_street=street, shipping_city=city, shipping_zip=zip_code,
            household_size=household_size, annual_income=income, hardware_type=hardware_type,
        )
        db.add(application)
        db.flush()  # assigns application.id
        db.add(SgoDocument(application_id=application.id, filename=filename,
                           content_type=content_type, data=data))
        db.commit()
        return {"message": "Application submitted successfully! We will review your income "
                           "verification and contact you regarding your student's equipment."}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"SGO application error: {str(e)}")
        raise HTTPException(status_code=400, detail="Unable to process application. Please try again.")
    finally:
        db.close()