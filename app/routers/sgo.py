"""Public SGO routes: the approved-state list and the student technology application.

The rules and the saving are in services/sgo.py.
"""
from fastapi import APIRouter, Depends, File, Form, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import OLD_PATH
from app.limiter import limiter
from app.schemas import Message, SgoState
from app.services import sgo
from app.services.errors import Invalid
from app.utils import verify_recaptcha

router = APIRouter()

APPLIED = ("Application submitted successfully! We will review your income "
           "verification and contact you regarding your student's equipment.")


def _apply(db: Session, form: sgo.ApplicationForm, proof: UploadFile, recaptcha_response: str) -> dict:
    if not verify_recaptcha(recaptcha_response):
        raise Invalid("Invalid reCAPTCHA. Please try again.")
    # Read one byte past the limit, so an oversized file is caught without reading all of it.
    sgo.apply(db, form, proof.file.read(sgo.MAX_PROOF_BYTES + 1), proof.filename)
    return {"message": APPLIED}


def application_form(
    parent_name: str = Form(...), email: str = Form(...), phone_number: str = Form(...),
    student_name: str = Form(...), student_grade: str = Form(...),
    state: str = Form(...), county: str = Form(...), district: str = Form(...), school: str = Form(...),
    shipping_street: str = Form(...), shipping_city: str = Form(...), shipping_zip: str = Form(...),
    household_size: int = Form(...), annual_income: float = Form(...), hardware_type: str = Form(...),
) -> sgo.ApplicationForm:
    return sgo.ApplicationForm(**locals())


@router.get("/api/sgo/get_approved_states/", dependencies=[OLD_PATH])
def get_approved_states(db: Session = Depends(get_db)):
    return sgo.approved_states(db)


@router.post("/api/sgo/apply/", dependencies=[OLD_PATH])
@limiter.limit("5/minute")
def apply_for_tech(request: Request, form: sgo.ApplicationForm = Depends(application_form),
                   verification_doc: UploadFile = File(...), recaptcha_response: str = Form(...),
                   db: Session = Depends(get_db)):
    return _apply(db, form, verification_doc, recaptcha_response)


# --- /api/v1 (S-1) ---------------------------------------------------------------

@router.get("/api/v1/sgo/states", response_model=list[SgoState])
def v1_states(db: Session = Depends(get_db)):
    """States with an active SGO bucket."""
    return sgo.approved_states(db)


@router.post("/api/v1/sgo/applications", response_model=Message, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
def v1_apply(request: Request, form: sgo.ApplicationForm = Depends(application_form),
             verification_doc: UploadFile = File(...), recaptcha_response: str = Form(...),
             db: Session = Depends(get_db)):
    """Multipart form: the fields of ApplicationForm, the proof-of-income file
    (verification_doc: PDF, PNG or JPG, 5 MB at most) and recaptcha_response."""
    return _apply(db, form, verification_doc, recaptcha_response)
