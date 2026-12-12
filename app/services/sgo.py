"""SGO (IRC Section 25F): the rules for applications and fulfillments, and the
workflows the routes call.

The top half is Justin's input rules (allowed values, cleaning, file checks);
they raise ValueError. The workflows below turn that into Invalid, check the
database through repositories/sgo.py, and commit.
"""
import math
import os
import re
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from enum import StrEnum

from sqlalchemy.orm import Session

from app.dependencies import CurrentUser
from app.repositories import sgo as repo
from app.services.errors import Conflict, Invalid, NotFound
from app.sgo_models import SgoApplication, SgoDocument, SgoState

# Each list of allowed values is one enum, the single place it is written down. StrEnum members
# are plain strings ("pending" == ApplicationStatus.PENDING), so the database and JSON see the same text.
# The form's <option> values must equal these exactly: tests/test_hotfix.py compares them both ways.
class ApplicationStatus(StrEnum):
    """An application's status: pending -> approved -> fulfilled, or pending -> rejected."""
    PENDING = "pending"
    APPROVED = "approved"
    FULFILLED = "fulfilled"
    REJECTED = "rejected"


class HardwareType(StrEnum):
    """The hardware_type <select> on pages/sgo_apply.html (it changed on Dec 5 and the old
    server list didn't, so every application was rejected)."""
    LAPTOP = "Laptop"
    TABLET = "Tablet"
    CALCULATOR = "Calculator"


class K12Grade(StrEnum):
    """The student_grade <select> on pages/sgo_apply.html."""
    KINDERGARTEN = "Kindergarten"
    G1 = "1"
    G2 = "2"
    G3 = "3"
    G4 = "4"
    G5 = "5"
    G6 = "6"
    G7 = "7"
    G8 = "8"
    G9 = "9"
    G10 = "10"
    G11 = "11"
    G12 = "12"


# The names the routes already use, so nothing else had to change.
STATUS_PENDING, STATUS_APPROVED, STATUS_FULFILLED, STATUS_REJECTED = ApplicationStatus
STATUSES = tuple(ApplicationStatus)
GRADES = tuple(K12Grade)
HARDWARE_TYPES = tuple(HardwareType)

MAX_HOUSEHOLD_SIZE = 6                      # the form's last option is "6+"
MAX_ANNUAL_INCOME = Decimal("10000000")
MAX_HARDWARE_COST = Decimal("5000")
MAX_PROOF_BYTES = 5 * 1024 * 1024           # 5 MB

# Names are placed inside onclick="..." handlers on the admin page, so only plain name
# characters are allowed (no parentheses, quotes other than apostrophes, semicolons, etc.).
_NAME_CHARS = re.compile(r"^(?:[^\W\d_]|[ .,'\u2019-])+$")
_ADDRESS_CHARS = re.compile(r"^[\w .,#'\u2019/&-]+$")
_REFERENCE_CHARS = re.compile(r"^[\w .,#/&:-]+$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE = re.compile(r"^[0-9 ()+.x-]{7,25}$")
_ZIP = re.compile(r"^\d{5}(?:-\d{4})?$")

_EXTENSIONS = {"application/pdf": ".pdf", "image/png": ".png", "image/jpeg": ".jpg"}


def _squash(value):
    return " ".join(str(value or "").split())


def clean_name(value, label):
    value = _squash(value)
    if not 2 <= len(value) <= 100:
        raise ValueError(f"{label} must be between 2 and 100 characters.")
    if not _NAME_CHARS.fullmatch(value) or not any(c.isalpha() for c in value):
        raise ValueError(f"{label} may only contain letters, spaces, hyphens, apostrophes, periods, and commas.")
    # A typographic apostrophe displays the same but can't break the admin page's buttons.
    return value.replace("'", "\u2019")


def clean_address(value, label, max_len):
    value = _squash(value)
    if not 1 <= len(value) <= max_len:
        raise ValueError(f"{label} must be between 1 and {max_len} characters.")
    if not _ADDRESS_CHARS.fullmatch(value):
        raise ValueError(f"{label} contains characters that are not allowed.")
    return value


def clean_reference(value, label, max_len=100):
    """Vendor name, order number, tracking number."""
    value = _squash(value)
    if not 1 <= len(value) <= max_len:
        raise ValueError(f"{label} must be between 1 and {max_len} characters.")
    if not _REFERENCE_CHARS.fullmatch(value):
        raise ValueError(f"{label} contains characters that are not allowed.")
    return value


def clean_email(value):
    value = _squash(value).lower()
    if len(value) > 254 or not _EMAIL.fullmatch(value):
        raise ValueError("Please enter a valid email address.")
    return value


def clean_phone(value):
    value = _squash(value)
    # a real phone number has at least 10 digits (the pattern alone also accepted things like "()()()()")
    if not _PHONE.fullmatch(value) or sum(c.isdigit() for c in value) < 10:
        raise ValueError("Please enter a valid phone number.")
    return value


def clean_zip(value):
    value = _squash(value)
    if not _ZIP.fullmatch(value):
        raise ValueError("Please enter a valid 5-digit ZIP code.")
    return value


def to_money(value, label, maximum, minimum=Decimal("0")):
    """Converts a number to an exact 2-decimal amount and range-checks it."""
    try:
        if value is None or not math.isfinite(float(value)):
            raise ValueError
        amount = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (ValueError, ArithmeticError):
        raise ValueError(f"{label} is not a valid amount.") from None
    if amount < minimum or amount > maximum:
        raise ValueError(f"{label} must be between ${minimum:,.2f} and ${maximum:,.2f}.")
    return amount


def sniff_document_type(data):
    """Identifies the file by its first bytes (never by its name). Returns a content type or None."""
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    return None


def safe_filename(original, content_type):
    """A harmless filename: cleaned stem plus an extension chosen from the detected type."""
    base = os.path.basename((original or "").replace("\\", "/"))
    stem = re.sub(r"[^A-Za-z0-9._ -]", "", os.path.splitext(base)[0]).strip(" .")[:80]
    return (stem or "proof-of-income") + _EXTENSIONS[content_type]


# --- Workflows ---------------------------------------------------------------------

def _clean(rule, *args, **kwargs):
    try:
        return rule(*args, **kwargs)
    except ValueError as e:
        raise Invalid(str(e)) from e


def approved_states(db: Session) -> list[dict]:
    """States with an active bucket, for the donate and apply dropdowns."""
    return [{"code": s.code, "name": s.name} for s in repo.active_states(db)]


@dataclass
class ApplicationForm:
    """What the apply page sends, as typed."""
    parent_name: str
    email: str
    phone_number: str
    student_name: str
    student_grade: str
    state: str
    school: str
    shipping_street: str
    shipping_city: str
    shipping_zip: str
    household_size: int
    annual_income: float
    hardware_type: str


def apply(db: Session, form: ApplicationForm, proof: bytes, proof_name: str | None) -> None:
    """Checks everything, then saves the application and its proof of income together."""
    parent = _clean(clean_name, form.parent_name, "Parent/guardian name")
    student = _clean(clean_name, form.student_name, "Student name")
    email = _clean(clean_email, form.email)
    phone = _clean(clean_phone, form.phone_number)
    street = _clean(clean_address, form.shipping_street, "Street address", 150)
    city = _clean(clean_address, form.shipping_city, "City", 80)
    zip_code = _clean(clean_zip, form.shipping_zip)
    income = _clean(to_money, form.annual_income, "Annual income", MAX_ANNUAL_INCOME)
    if form.student_grade not in GRADES:
        raise Invalid("Please choose a valid grade.")
    if form.hardware_type not in HARDWARE_TYPES:
        raise Invalid("Please choose the equipment you need.")
    if not 1 <= form.household_size <= MAX_HOUSEHOLD_SIZE:
        raise Invalid("Please choose a valid household size.")

    if not proof:
        raise Invalid("Please attach your proof of income.")
    if len(proof) > MAX_PROOF_BYTES:
        raise Invalid("The proof of income file is too large (5 MB maximum).")
    content_type = sniff_document_type(proof)
    if content_type is None:
        raise Invalid("Proof of income must be a PDF, PNG, or JPG file.")

    state = repo.active_state(db, form.state.strip().upper())
    if state is None:
        raise Invalid("That state is not currently participating in the SGO program.")
    school_typed = " ".join(form.school.split())
    if not school_typed:
        raise Invalid("Please enter a school name.")
    # The schools table names states in full ("Idaho") while SGO buckets are
    # keyed by code ("ID"); either is accepted. The school name is matched
    # without regard to case, and saved with the table's spelling.
    school = repo.find_school(db, (state.code, state.name), school_typed)
    if school is None:
        raise Invalid("Please enter a valid school name in the selected state.")
    if repo.open_application_exists(db, email, student, (STATUS_PENDING, STATUS_APPROVED)):
        raise Invalid("An application for this student is already on file.")

    repo.add_application(
        db,
        SgoApplication(
            status=STATUS_PENDING,
            parent_name=parent, email=email, phone_number=phone,
            student_name=student, student_grade=form.student_grade,
            state_code=state.code, school_name=school,
            shipping_street=street, shipping_city=city, shipping_zip=zip_code,
            household_size=form.household_size, annual_income=income, hardware_type=form.hardware_type,
        ),
        SgoDocument(filename=safe_filename(proof_name, content_type), content_type=content_type, data=proof),
    )
    db.commit()


def all_states(db: Session) -> list[dict]:
    """Every configured state, active or not, for the admin's state list (Justin, Dec 2026)."""
    return [
        {"code": s.code, "name": s.name, "is_active": bool(s.is_active),
         "total_raised": float(s.total_raised or 0), "total_spent": float(s.total_spent or 0)}
        for s in repo.all_states(db)
    ]


def add_state(db: Session, code: str, name: str, is_active: bool = True) -> str:
    """A newly approved SGO state, with an empty bucket. Returns its display name."""
    code = code.strip().upper()
    name = " ".join(name.split())
    if len(code) != 2 or not code.isalpha():
        raise Invalid("State code must be a 2-letter abbreviation.")
    if not name:
        raise Invalid("State name is required.")
    if repo.state_exists(db, code):
        raise Invalid(f"{name} ({code}) is already in sgo_states.")
    repo.add_state(db, SgoState(code=code, name=name, is_active=bool(is_active),
                                total_raised=Decimal("0.00"), total_spent=Decimal("0.00")))
    db.commit()
    return f"{name} ({code})"


def set_state_active(db: Session, code: str, is_active: bool) -> str:
    """Opens or closes a state's bucket to applications and donations."""
    code = code.strip().upper()
    if not repo.set_state_active(db, code, bool(is_active)):
        db.rollback()
        raise NotFound("State not found.")
    db.commit()
    return code


def buckets(db: Session) -> list[dict]:
    return [
        {
            "state_code": s.code,
            "state_name": s.name,
            "is_active": s.is_active,
            "available_balance": float(s.total_raised - s.total_spent),
            "total_raised": float(s.total_raised),
            "total_spent": float(s.total_spent),
        }
        for s in repo.active_states(db)
    ]


def _money(value):
    return None if value is None else float(value)


def list_applications(db: Session, state: str = "ALL", status: str = STATUS_PENDING) -> list[dict]:
    status = status.strip().lower()
    if status not in STATUSES:
        raise Invalid("Unknown status filter.")
    state = state.strip().upper()
    return [
        {
            "id": a.id,
            "status": a.status,
            "state_code": a.state_code,
            "student_name": a.student_name,
            "student_grade": a.student_grade,
            "school_name": a.school_name,
            "shipping_street": a.shipping_street,
            "shipping_city": a.shipping_city,
            "shipping_zip": a.shipping_zip,
            "household_size": a.household_size,
            "annual_income": _money(a.annual_income),
            "hardware_type": a.hardware_type,
            "hardware_cost": _money(a.hardware_cost),
            "verification_doc_url": f"/api/v1/admin/sgo/applications/{a.id}/document",
        }
        for a in repo.applications(db, status, None if state == "ALL" else state)
    ]


def approve(db: Session, caller: CurrentUser, application_id: int) -> None:
    """pending -> approved. Safe against double clicks: only one request can move it."""
    moved = repo.move_application(db, application_id, STATUS_PENDING, status=STATUS_APPROVED,
                                  approved_at=repo.now(), approved_by=caller.id)
    if not moved:
        db.rollback()
        if repo.get_application(db, application_id) is None:
            raise NotFound("Application not found.")
        raise Conflict("Only pending applications can be approved.")
    db.commit()


def reject(db: Session, caller: CurrentUser, application_id: int) -> None:
    """pending -> rejected. Assumption: the admin page on main has a Reject button
    and a Rejected filter but no route behind them yet; this is the simplest
    version (pending only, no reason recorded, no email). A rejected family can
    apply again, since only pending and approved applications count as on file."""
    moved = repo.move_application(db, application_id, STATUS_PENDING, status=STATUS_REJECTED)
    if not moved:
        db.rollback()
        if repo.get_application(db, application_id) is None:
            raise NotFound("Application not found.")
        raise Conflict("Only pending applications can be rejected.")
    db.commit()


@dataclass
class Fulfillment:
    state_code: str
    vendor_name: str
    vendor_order_number: str
    tracking_number: str
    hardware_cost: float


def fulfill(db: Session, caller: CurrentUser, application_id: int, order: Fulfillment) -> None:
    """approved -> fulfilled, paid out of the state's bucket, and written to the ledger.
    All three happen or none do."""
    state_code = order.state_code.strip().upper()
    vendor = _clean(clean_reference, order.vendor_name, "Vendor name")
    order_number = _clean(clean_reference, order.vendor_order_number, "Vendor order number")
    tracking = _clean(clean_reference, order.tracking_number, "Tracking number")
    cost = _clean(to_money, order.hardware_cost, "Hardware cost", MAX_HARDWARE_COST, minimum=Decimal("0.01"))

    application = repo.get_application(db, application_id)
    if application is None:
        raise NotFound("Application not found.")
    if application.state_code != state_code:
        raise Invalid("The state bucket does not match this application.")
    if not repo.move_application(db, application_id, STATUS_APPROVED, status=STATUS_FULFILLED,
                                 fulfilled_at=repo.now(), hardware_cost=cost):
        db.rollback()
        raise Conflict("Only approved applications can be fulfilled.")
    if not repo.spend(db, state_code, cost):
        db.rollback()
        raise Invalid(f"The {state_code} bucket does not have enough available balance to cover this order.")
    repo.add_fulfillment(db, application_id=application_id, state_code=state_code, vendor_name=vendor,
                         vendor_order_number=order_number, tracking_number=tracking,
                         hardware_cost=cost, created_by=caller.id)
    db.commit()


def proof_of_income(db: Session, application_id: int) -> SgoDocument:
    doc = repo.document(db, application_id)
    if doc is None:
        raise NotFound("Document not found.")
    return doc
