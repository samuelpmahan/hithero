"""Validating new users: who may see and approve whom.

Every action (approve, report, mark-emailed, delete) writes a row to the
validation audit log in the same transaction, so there is no action without
its row. Admins read the log on the admin page.
"""
import datetime

from sqlalchemy.orm import Session

from app.dependencies import CurrentUser
from app.models import NewUsers
from app.services.emailer import send_validation_email
from app.repositories import audit, teachers, users
from app.services.errors import Forbidden, NotFound


def _log(db: Session, caller: CurrentUser, action: str, pending: NewUsers) -> None:
    audit.add(db, created_at=datetime.datetime.now(datetime.UTC).replace(tzinfo=None), action=action,
              actor_user_id=caller.id, actor_email=caller.email, actor_role=caller.role,
              subject_email=pending.email, subject_name=pending.name, state=pending.state,
              county=pending.county, district=pending.district, school=pending.school)


def audit_log(db: Session, limit: int = 200, teachers_only: bool = False):
    return audit.recent(db, limit, actor_role="teacher" if teachers_only else None)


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
    _log(db, caller, "approve", pending)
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


def delete(db: Session, caller: CurrentUser, email: str) -> None:
    pending = users.get_pending(db, email)
    if not pending:
        raise NotFound("User not found in new_users")
    _log(db, caller, "delete", pending)
    users.delete_pending(db, email)
    db.commit()


def flag(db: Session, caller: CurrentUser, email: str, **flags: int) -> None:
    """Set report=1 or emailed=1 on a pending user (teachers: their own district only)."""
    pending = users.get_pending(db, email)
    if not pending:
        raise NotFound("User not found in new_users")
    check_can_act_on(db, caller, pending)
    _log(db, caller, "report" if flags.get("report") else "mark-emailed", pending)
    users.flag_pending(db, email, **flags)
    db.commit()
