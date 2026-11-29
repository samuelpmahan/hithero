"""Teacher selection: a random teacher, and picking the next Teacher of the Day."""
import datetime

from sqlalchemy.orm import Session

from app.models import TeacherList
from app.repositories import teachers

# A teacher is featured again only after this long, unless everyone has been.
TOD_REPEAT_AFTER = datetime.timedelta(days=90)


def fetch_random_teacher(db: Session) -> TeacherList | None:
    return teachers.random_teacher(db)


def fetch_teacher_for_tod(db: Session) -> TeacherList | None:
    """A random teacher not featured in the last 90 days (or never featured).

    If everyone was featured within 90 days, the teacher featured longest
    ago. None only when there are no teachers. Does not change any data;
    the caller stamps last_TOD.

    This used to loop "while True" over random picks, which never returned
    once every teacher had been featured recently and hung the daily job.
    """
    return teachers.pick_teacher_of_the_day(db, datetime.datetime.utcnow() - TOD_REPEAT_AFTER)
