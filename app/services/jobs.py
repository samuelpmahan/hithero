"""Scheduled jobs: Teacher of the Day, and the weekly reminder emails.

Each job is a function that takes a database session and returns a short
summary. run_job(name) opens the session, logs when the job starts and how
it ended, and never raises, so a failed job shows up in the log instead of
vanishing in a background thread.

A cron service starts them through POST /api/v1/internal/jobs/{name} (see
routers/internal.py). The job names are the keys of JOBS.
"""
import datetime
import logging
import time

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.repositories import teachers, users
from app.services.emailer import (
    send_pending_validation_email,
    send_profile_reminder_email,
    send_teacher_of_the_day_email,
    send_validation_reminder_email,
)
from app.services.teachers import fetch_teacher_for_tod

logger = logging.getLogger(__name__)


def teacher_of_the_day(db: Session) -> str:
    """Daily: pick a teacher not featured in 90 days, stamp last_TOD, email them."""
    chosen = fetch_teacher_for_tod(db)
    if not chosen:
        return "no teachers to choose from"
    teachers.stamp_teacher_of_the_day(db, chosen.id, datetime.datetime.utcnow())
    db.commit()
    email = users.email_by_id(db, chosen.regUserID)
    if not email:
        return f"picked teacher {chosen.id}; no email on file, none sent"
    send_teacher_of_the_day_email(recipient_email=email, recipient_name=chosen.name, url_id=chosen.url_id)
    return f"picked teacher {chosen.id}; email sent"


def district_validation_digest(db: Session) -> str:
    """Wednesday: tell validated teachers in each district who is waiting there."""
    sent = skipped = 0
    for state, county, district in users.pending_districts(db):
        recipients = users.teacher_emails_in_district(db, state, county, district)
        if not recipients:
            logger.info("No validated teachers in %s to tell; skipped", district)
            skipped += 1
            continue
        waiting = users.list_pending_in_district(db, state, county, district)
        teacher_lines = [f"- {t.name} ({t.school})" for t in waiting]
        for email in recipients:
            send_pending_validation_email(email, district, teacher_lines)
            sent += 1
    return f"{sent} emails sent; {skipped} districts with nobody to tell"


def profile_reminders(db: Session) -> str:
    """Tuesday: remind validated users who haven't made a teacher page yet."""
    waiting = users.without_profile(db)
    for user in waiting:
        send_profile_reminder_email(user.email)
    return f"{len(waiting)} reminders sent"


def validation_reminders(db: Session) -> str:
    """Thursday: remind people still waiting for validation."""
    waiting = users.list_pending(db)
    for user in waiting:
        send_validation_reminder_email(user.email)
    return f"{len(waiting)} reminders sent"


JOBS = {
    "teacher-of-the-day": teacher_of_the_day,
    "district-validation-digest": district_validation_digest,
    "profile-reminders": profile_reminders,
    "validation-reminders": validation_reminders,
}


def run_job(name: str) -> bool:
    """Run one job in its own session. Logs start, end and outcome; returns whether it succeeded."""
    job = JOBS[name]
    started = time.monotonic()
    logger.info("Job %s started", name)
    db = SessionLocal()
    try:
        summary = job(db)
    except Exception:
        db.rollback()
        logger.exception("Job %s failed after %.1fs", name, time.monotonic() - started)
        return False
    finally:
        db.close()
    logger.info("Job %s finished in %.1fs: %s", name, time.monotonic() - started, summary)
    return True
