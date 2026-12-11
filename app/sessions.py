"""Login sessions: what goes in the cookie at login, and the check that runs on every request.

The login lives in Starlette's signed session cookie (HttpOnly, Secure, SameSite=Lax).
The cookie can't be forged without SECRET_KEY, but on its own a signed cookie can't
be taken back: a copy keeps working until it expires, and the role inside it never
changes. So on every request from a logged-in browser, SessionCheckMiddleware
looks the account up and

- logs the browser out if the account is gone (deleted, or never validated);
- logs it out if the password has changed since login. The cookie holds a
  fingerprint of the password hash (an HMAC, so it gives nothing away), so
  changing or resetting a password signs out every other browser. That is also
  how a user, or an admin for them, ends a stolen session;
- copies the account's current role and email into the session, so a demoted
  admin loses admin rights on their next request, not when the cookie expires.

Sessions from before this check have no fingerprint, so everyone logs in once
more after the deploy.
"""
import hashlib
import hmac
import logging

from starlette.concurrency import run_in_threadpool

from app.config import settings

logger = logging.getLogger(__name__)

# How long a login lasts without activity on that browser (Starlette re-issues the cookie on each response).
SESSION_MAX_AGE = 7 * 24 * 60 * 60

# Only these keys are the login. The other session keys hold the teacher page being browsed.
LOGIN_KEYS = ("user_id", "user_role", "user_email", "pw")


def password_fingerprint(password_hash: str | None) -> str:
    return hmac.new(settings.secret_key.encode(), (password_hash or "").encode(), hashlib.sha256).hexdigest()[:32]


def start(session: dict, user) -> None:
    """Log in. Anything from before the login (including a planted session) is dropped."""
    session.clear()
    session["user_email"] = user.email
    session["user_role"] = user.role
    session["user_id"] = user.id
    session["pw"] = password_fingerprint(user.password)


def end(session: dict) -> None:
    for key in LOGIN_KEYS:
        session.pop(key, None)


def keep_after_password_change(session: dict, new_password_hash: str) -> None:
    """The browser that changed the password stays logged in; every other one is signed out."""
    session["pw"] = password_fingerprint(new_password_hash)


def check(session: dict, user) -> None:
    """user is the account row for session["user_id"], or None if it no longer exists."""
    if user is None or not hmac.compare_digest(session.get("pw") or "", password_fingerprint(user.password)):
        end(session)
        return
    session["user_role"] = user.role
    session["user_email"] = user.email


def _check_with_database(session: dict) -> None:
    from app.database import SessionLocal
    from app.repositories import users

    with SessionLocal() as db:
        check(session, users.get_by_id(db, session["user_id"]))


class SessionCheckMiddleware:
    """Runs check() before every request from a logged-in browser.

    Must be added BEFORE SessionMiddleware (Starlette runs the last-added middleware
    first), so the session is already decoded when this runs. Static files skip it.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and not scope["path"].startswith("/static/"):
            session = scope.get("session")
            if session and session.get("user_id") is not None:
                await run_in_threadpool(_check_with_database, session)
        await self.app(scope, receive, send)
