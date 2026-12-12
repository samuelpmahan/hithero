"""Teacher selection: a random teacher, and picking the next Teacher of the Day."""
import datetime

from sqlalchemy.orm import Session

from app.models import TeacherList
from app.repositories import teachers
from app.utils import utcnow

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
    return teachers.pick_teacher_of_the_day(db, utcnow() - TOD_REPEAT_AFTER)


# Background picture for a teacher page header, by state (was in teacher.html).
REGIONS = {
    "PNW": ["Washington", "Oregon", "Idaho"],
    "Cali": ["California"],
    "Rocky_Mountians": ["Utah", "Montana", "Colorado"],  # the file is spelled this way
    "South_West": ["Nevada", "Arizona", "New Mexico"],
    "South_Central": ["Texas", "Oklahoma", "Wyoming"],
    "Plains": ["North Dakota", "South Dakota", "Nebraska", "Kansas", "Minnesota", "Iowa"],
    "Lower_Mississippi": ["Missouri", "Arkansas", "Tennessee", "Mississippi", "Louisiana"],
    "Great_Lakes": ["Michigan", "Wisconsin", "Illinois", "Indiana", "Ohio"],
    "MidEast": ["Pennsylvania", "New York", "New Jersey", "Delaware", "Maryland", "West Virginia"],
    "South_East": ["Kentucky", "North Carolina", "South Carolina", "Georgia", "Alabama", "Virginia"],
    "Florida": ["Florida"],
    "New_England": ["Maine", "Vermont", "New Hampshire", "Massachusetts", "Rhode Island", "Connecticut"],
    "Alaska": ["Alaska"],
    "Hawaii": ["Hawaii"],
    "DC": ["District Of Columbia"],
    "US-Caribbean": ["Puerto Rico", "Virgin Islands"],
    "US-Pacific": ["Guam", "Northern Mariana Islands", "American Samoa"],
    "Armed-Forces": ["Armed Forces Africa", "Armed Forces Americas", "Armed Forces Canada",
                     "Armed Forces Europe", "Armed Forces Middle East", "Armed Forces Pacific"],
}
_REGION_OF = {state: region for region, states in REGIONS.items() for state in states}


def region_image(state: str | None) -> str | None:
    """/static/images/regions/<region>.jpg for the state, or None."""
    region = _REGION_OF.get((state or "").title())
    return f"/static/images/regions/{region}.jpg" if region else None
