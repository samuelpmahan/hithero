"""The school directory behind the registration dropdowns: admins add schools here
(Justin, Dec 2026)."""
from sqlalchemy.orm import Session

from app.models import School
from app.repositories import schools
from app.services.errors import Invalid


def _squash(value: str) -> str:
    return " ".join(value.split())


def _state_name(value: str) -> str:
    """"washington" or "WASHINGTON" -> "Washington"; mixed case is kept as typed."""
    cleaned = _squash(value)
    return cleaned.title() if cleaned.isupper() or cleaned.islower() else cleaned


def add(db: Session, state: str, county: str, district: str, school_name: str) -> str:
    """Adds one school. County, district and school are stored in capitals, as the
    existing rows are. Returns the confirmation message."""
    state = _state_name(state)
    county, district, school_name = (_squash(v).upper() for v in (county, district, school_name))
    if not all((state, county, district, school_name)):
        raise Invalid("State, county, district, and school name are all required.")
    where = f"'{school_name}' under '{district}' ({county}, {state})"
    if schools.exists(db, state, county, district, school_name):
        raise Invalid(f"{where} already exists.")
    schools.add(db, School(state=state, county=county, district=district, school_name=school_name))
    db.commit()
    return f"Added {where}."
