"""Accounts: registering, logging in, passwords and admin account changes."""

import datetime
import logging
import secrets

from sqlalchemy.orm import Session

from app.config import settings
from app import passwords
from app.passwords import hash_password, verify_password
from app.repositories import forum, teachers, users
from app.services.emailer import send_password_reset_email, send_registration_email
from app.services.errors import Forbidden, Invalid, NotFound
from app.utils import site_url

logger = logging.getLogger(__name__)

RESET_TOKEN_LIFETIME = datetime.timedelta(hours=1)
MIN_PASSWORD_LENGTH = 8


def check_new_password(password: str) -> None:
    """Rules for a password being set now (existing passwords are never re-checked)."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise Invalid(f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.")


def choose_password_scheme(db: Session) -> bool:
    """At startup: argon2 for new passwords if the columns can hold it (see passwords.py).
    If the check itself fails, stay on sha256_crypt, which always fits."""
    try:
        length = users.password_column_length(db)
    except Exception:
        logger.warning("Could not read the password column length; new passwords stay sha256_crypt.", exc_info=True)
        return passwords.choose_scheme(0)
    return passwords.choose_scheme(length)


def register(db: Session, *, name, email, phone_number, password, confirm_password, state, county, district, school) -> str:
    """Queue a new teacher for validation. Returns the message for the page."""
    if users.email_registered(db, email):
        return "User with this email already exists."
    if users.email_pending(db, email):
        return "User with this email is already in the registration queue."
    if password != confirm_password:
        return "Password do not match."
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"Password must be at least {MIN_PASSWORD_LENGTH} characters long."
    users.add_pending(db, name=name, email=email, state=state, county=county, district=district, school=school,
                      phone_number=phone_number, password=hash_password(password), role="teacher", report=0, emailed=0)
    db.commit()
    send_registration_email(email)
    return "User registered successfully. You should recieve an email shortly. Please check your spam folder"


def authenticate(db: Session, email: str, password: str):
    """The registered user for these credentials, or None."""
    user = users.get_by_email(db, email)
    if not user or not verify_password(password, user.password):
        return None
    if passwords.needs_rehash(user.password):
        _upgrade_hash(db, user.id, password)
    return user


def _upgrade_hash(db: Session, user_id: int, password: str) -> None:
    """Replace an old hash with argon2 at login. A failure is logged and the login goes on."""
    try:
        users.set_password_by_id(db, user_id, hash_password(password))
        db.commit()
    except Exception:
        db.rollback()
        logger.warning("Could not upgrade the password hash of user %s; it stays as it was.", user_id, exc_info=True)


def change_password(db: Session, user_id: int, old_password: str, new_password: str) -> str | None:
    """The new hash (sessions.py keeps the caller's own browser logged in with it),
    or None if old_password is wrong."""
    if not verify_password(old_password, users.password_hash(db, user_id)):
        return None
    check_new_password(new_password)
    new_hash = hash_password(new_password)
    users.set_password_by_id(db, user_id, new_hash)
    db.commit()
    return new_hash


def request_password_reset(db: Session, email: str) -> bool:
    """Email a one-hour reset link if the address has an account.

    Returns whether it did; the caller answers the same either way.
    """
    if not users.email_registered(db, email):
        return False
    token = secrets.token_urlsafe(32)
    users.add_reset_token(db, email, token, datetime.datetime.utcnow() + RESET_TOKEN_LIFETIME)
    db.commit()
    send_password_reset_email(email, site_url(f"/pages/reset_password.html?token={token}"))
    return True


def reset_password(db: Session, token: str, new_password: str, confirm_password: str) -> None:
    """Set a new password from a mailed token. Each token works once."""
    if new_password != confirm_password:
        raise Invalid("Passwords do not match.")
    check_new_password(new_password)
    reset = users.get_usable_reset_token(db, token, datetime.datetime.utcnow())
    if not reset:
        raise Invalid("Invalid or expired reset token.")
    users.set_password_by_email(db, reset.email, hash_password(new_password))
    reset.used = 1
    db.commit()


def check_admin_secret(supplied: str) -> None:
    """Sensitive admin actions also need the server's admin secret."""
    if not settings.admin_secret or not secrets.compare_digest(supplied.encode(), settings.admin_secret.encode()):
        raise Forbidden("Invalid administrator secret provided.")


def delete_account(db: Session, email: str) -> None:
    """Delete a registered user and their teacher page.

    Their forum posts and comments stay up, credited to the "deleted user"
    placeholder account (Sam, 2026-11-30: anonymise for now). Their votes
    are dropped, but the totals they added to stay.
    """
    target = users.get_by_email(db, email)
    if not target or target.email == users.DELETED_USER_EMAIL:
        raise NotFound(f"User account linked to '{email}' not found.")
    if forum.user_has_activity(db, target.id):
        forum.hand_over_activity(db, target.id, users.deleted_user_id(db))
    teachers.delete_for_user(db, target.id)
    users.delete_by_email(db, email)
    db.commit()


def check_new_admin_password(password: str, confirm_password: str) -> None:
    if password != confirm_password:
        raise Invalid("Passwords do not match.")
    if len(password) < 8:
        raise Invalid("Password must be at least 8 characters long.")


def create_admin(db: Session, email: str, password: str) -> None:
    if users.email_registered(db, email) or users.email_pending(db, email):
        raise Invalid("An account with this email already exists.")
    check_new_password(password)
    users.create_admin(db, email, hash_password(password))
    db.commit()
