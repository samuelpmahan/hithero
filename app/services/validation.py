"""Validating new users: who may see and approve whom."""

from sqlalchemy.orm import Session

from app.dependencies import CurrentUser
from app.models import NewUsers
from app.services.emailer import send_validation_email
from app.repositories import teachers, users
from app.services.errors import Forbidden, NotFound


def get_pending(db: Session, pending_id: int) -> NewUsers:
    pending = users.get_pending_by_id(db, pending_id)
    if not pending:
        raise NotFound("User not found in new_users")
    return pending


def validate(db: Session, caller: CurrentUser, email: str) -> None:
    """Old path: validate by email (see approve)."""
    pending = users.get_pending(db, email)
    if not pending:
        raise NotFound("User not found in new_users")
    approve(db, caller, pending)


def approve(db: Session, caller: CurrentUser, pending: NewUsers) -> None:
    """Move a pending user into registered_users and email them.

    Admins may validate anyone; teachers only people in their own
    state, county and district.
    """
    if caller.role == "teacher":
        own = teachers.get_by_user_id(db, caller.id)
        if not own or (pending.state, pending.county, pending.district) != (own.state, own.county, own.district):
            raise Forbidden("You can only validate teachers in your own district.")
    address = pending.email
    users.promote_pending(db, pending)
    db.commit()
    send_validation_email(address)


def _as_dict(u) -> dict:
    return {"name": u.name, "email": u.email, "state": u.state, "district": u.district, "school": u.school,
            "phone_number": u.phone_number, "report": u.report, "emailed": u.emailed}


def pending_for(db: Session, role: str, state=None, county=None, district=None) -> list[dict]:
    """Pending users the caller may see: all of them for admins, those in
    the given district for teachers (and nobody else)."""
    if role == "admin":
        return [_as_dict(u) for u in users.list_pending(db)]
    if role == "teacher":
        return [_as_dict(u) for u in users.list_pending_in_district(db, state, county, district)]
    return []


def visible_to(db: Session, caller: CurrentUser) -> list[NewUsers]:
    """Pending users the caller may see: everyone for admins; for a teacher,
    those in the district of their own teacher page (from the database, not
    the session)."""
    if caller.role == "admin":
        return users.list_pending(db)
    own = teachers.get_by_user_id(db, caller.id)
    if not own:
        raise NotFound("Your account does not have a database listing")
    return users.list_pending_in_district(db, own.state, own.county, own.district)


def check_can_act_on(db: Session, caller: CurrentUser, pending: NewUsers) -> None:
    """Teachers may report or mark people in their own district only."""
    if caller.role == "admin":
        return
    own = teachers.get_by_user_id(db, caller.id)
    if not own or (pending.state, pending.county, pending.district) != (own.state, own.county, own.district):
        raise Forbidden("You can only act on teachers in your own district.")


def delete(db: Session, email: str) -> None:
    if not users.email_pending(db, email):
        raise NotFound("User not found in new_users")
    users.delete_pending(db, email)
    db.commit()


def flag(db: Session, email: str, **flags: int) -> None:
    """Set report=1 or emailed=1 on a pending user."""
    users.flag_pending(db, email, **flags)
    db.commit()
