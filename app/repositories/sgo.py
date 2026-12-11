"""SGO tables: state buckets, applications, proof-of-income files and the fulfillment ledger.

The status changes are single UPDATE ... WHERE status = <from> statements, so
two admins clicking at once can't both win: the loser's update matches no row.
"""
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import School
from app.sgo_models import SgoApplication, SgoDocument, SgoFulfillment, SgoState


def active_states(db: Session) -> list[SgoState]:
    query = select(SgoState).where(SgoState.is_active == True).order_by(SgoState.name)  # noqa: E712
    return db.execute(query).scalars().all()


def all_states(db: Session) -> list[SgoState]:
    return db.execute(select(SgoState).order_by(SgoState.name)).scalars().all()


def state_exists(db: Session, code: str) -> bool:
    return db.execute(select(SgoState.code).where(SgoState.code == code)).first() is not None


def add_state(db: Session, state: SgoState) -> None:
    db.add(state)


def set_state_active(db: Session, code: str, is_active: bool) -> bool:
    """False if there is no such state."""
    result = db.execute(update(SgoState).where(SgoState.code == code).values(is_active=is_active))
    return result.rowcount == 1


def active_state(db: Session, code: str) -> SgoState | None:
    query = select(SgoState).where((SgoState.code == code) & (SgoState.is_active == True))  # noqa: E712
    return db.execute(query).scalar_one_or_none()


def find_school(db: Session, state_names: tuple[str, ...], school: str) -> str | None:
    """The school's name as the schools table spells it, or None. state_names: every
    spelling the table might use for the state (code and name); all matching ignores case.

    SEAM: the only place SGO code reads a teacher-site table (the school
    directory). When the SGO moves to its own app, give it its own copy of
    the schools list and change only this function (app/sgo_info.txt)."""
    query = select(School.school_name).where(
        func.lower(School.state).in_([n.lower() for n in state_names])
        & (func.lower(School.school_name) == school.lower())
    ).limit(1)
    return db.execute(query).scalar()


def open_application_exists(db: Session, email: str, student_name: str, open_statuses: tuple[str, ...]) -> bool:
    query = select(SgoApplication.id).where(
        (SgoApplication.email == email)
        & (func.lower(SgoApplication.student_name) == student_name.lower())
        & SgoApplication.status.in_(open_statuses)
    ).limit(1)
    return db.execute(query).first() is not None


def add_application(db: Session, application: SgoApplication, document: SgoDocument) -> None:
    db.add(application)
    db.flush()  # assigns application.id
    document.application_id = application.id
    db.add(document)


def applications(db: Session, status: str, state_code: str | None = None) -> list[SgoApplication]:
    """Oldest first, so the queue is worked in order."""
    query = select(SgoApplication).where(SgoApplication.status == status)
    if state_code:
        query = query.where(SgoApplication.state_code == state_code)
    return db.execute(query.order_by(SgoApplication.created_at, SgoApplication.id)).scalars().all()


def get_application(db: Session, application_id: int) -> SgoApplication | None:
    return db.get(SgoApplication, application_id)


def move_application(db: Session, application_id: int, from_status: str, **values) -> bool:
    """Sets the application's new status and fields only if it is still in from_status.
    False when it isn't (missing, or someone else moved it first)."""
    result = db.execute(
        update(SgoApplication)
        .where((SgoApplication.id == application_id) & (SgoApplication.status == from_status))
        .values(**values)
    )
    return result.rowcount == 1


def spend(db: Session, state_code: str, amount: Decimal) -> bool:
    """Takes amount out of the state's bucket only if its balance covers it."""
    result = db.execute(
        update(SgoState)
        .where((SgoState.code == state_code) & ((SgoState.total_raised - SgoState.total_spent) >= amount))
        .values(total_spent=SgoState.total_spent + amount)
    )
    return result.rowcount == 1


def add_fulfillment(db: Session, **values) -> None:
    db.add(SgoFulfillment(**values))


def document(db: Session, application_id: int) -> SgoDocument | None:
    query = select(SgoDocument).where(SgoDocument.application_id == application_id)
    return db.execute(query).scalar_one_or_none()


def now():
    """The database's clock, for approved_at and fulfilled_at."""
    return func.now()
