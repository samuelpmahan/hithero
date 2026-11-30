"""The validation audit log (validation_audit)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ValidationAudit


def add(db: Session, **values) -> None:
    db.add(ValidationAudit(**values))


def recent(db: Session, limit: int, actor_role: str | None = None) -> list[ValidationAudit]:
    """Newest first. actor_role="teacher" keeps only actions taken by teachers."""
    query = select(ValidationAudit).order_by(ValidationAudit.created_at.desc(), ValidationAudit.id.desc()).limit(limit)
    if actor_role:
        query = query.where(ValidationAudit.actor_role == actor_role)
    return db.execute(query).scalars().all()
