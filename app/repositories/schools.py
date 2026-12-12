"""School directory lookups: the registration dropdowns and the public school pages."""
from sqlalchemy import String, cast, select
from sqlalchemy.orm import Session

from app.models import School, TeacherList


def list_states(db: Session) -> list[str]:
    return [row[0] for row in db.execute(select(School.state).distinct()).all()]


def list_counties(db: Session, state: str) -> list[str]:
    query = select(School.county).distinct().where(School.state == state)
    return [row[0] for row in db.execute(query).all()]


def list_districts(db: Session, state: str, county: str) -> list[str]:
    query = select(School.district).distinct().where((School.state == state) & (School.county == county))
    return [row[0] for row in db.execute(query).all()]


def list_schools(db: Session, state: str, county: str, district: str) -> list[str]:
    query = select(School.school_name).distinct().where(
        (School.state == state) & (School.county == county) & (School.district == district)
    )
    return [row[0] for row in db.execute(query).all()]


def exists(db: Session, state: str, county: str, district: str, school_name: str) -> bool:
    query = select(School.id).where(
        (School.state == state) & (School.county == county)
        & (School.district == district) & (School.school_name == school_name)
    ).limit(1)
    return db.execute(query).first() is not None


def add(db: Session, school: School) -> None:
    db.add(school)


def get(db: Session, school_id: int) -> School | None:
    return db.get(School, school_id)


def id_for(db: Session, state, county, district, school_name) -> int | None:
    """The directory id of a teacher's school, matched on all four columns (teacher rows store names, not ids)."""
    query = select(School.id).where(
        (School.state == state) & (School.county == county)
        & (School.district == district) & (School.school_name == school_name)
    ).order_by(School.id).limit(1)
    row = db.execute(query).first()
    return row[0] if row else None


def with_teachers(db: Session) -> list[tuple[int, str]]:
    """(id, school_name) of every school that has at least one teacher page, for the sitemap."""
    has_teacher = select(TeacherList.id).where(
        (cast(TeacherList.state, String) == School.state) & (cast(TeacherList.county, String) == School.county)
        & (cast(TeacherList.district, String) == School.district)
        & (cast(TeacherList.school, String) == School.school_name)
        & TeacherList.url_id.is_not(None)
    ).exists()
    query = select(School.id, School.school_name).where(has_teacher).order_by(School.id)
    return [(school_id, name) for school_id, name in db.execute(query).all()]
