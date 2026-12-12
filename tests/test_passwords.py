"""BE2-11: argon2 for new passwords when the columns can hold it, sha256_crypt otherwise.

Production's password column length is unknown (schema assumption B12), so
the app reads it at startup and picks; these tests cover both outcomes.
"""
import pytest
from passlib.hash import sha256_crypt

from app import passwords
from tests import helpers
from tests.helpers import fresh_db, outbox, requires_db  # noqa: F401  (fixtures)
from tests.seed import SEED_PASSWORD


@pytest.fixture
def scheme():
    """Lets a test pick the scheme, and puts the old one back after."""
    before = passwords.uses_argon2()
    yield passwords.choose_scheme
    passwords.choose_scheme(None if before else 0)


def test_scheme_follows_the_column_length(scheme):
    assert scheme(None)
    assert scheme(-1)
    assert scheme(passwords.ARGON2_HASH_LENGTH)
    assert not scheme(passwords.ARGON2_HASH_LENGTH - 1)
    assert not scheme(0)


def test_both_kinds_of_hash_verify(scheme):
    scheme(-1)
    new = passwords.hash_password("pw")
    assert new.startswith("$argon2id$")
    assert len(new) <= passwords.ARGON2_HASH_LENGTH
    old = sha256_crypt.hash("pw")
    assert passwords.verify_password("pw", new)
    assert passwords.verify_password("pw", old)
    assert not passwords.verify_password("nope", new)
    assert not passwords.verify_password("nope", old)
    assert not passwords.verify_password("pw", "garbage")
    assert not passwords.verify_password("pw", None)
    assert passwords.needs_rehash(old)
    assert not passwords.needs_rehash(new)

    scheme(77)  # a column that only fits sha256_crypt
    assert passwords.hash_password("pw").startswith("$5$")
    assert not passwords.needs_rehash(old)
    assert passwords.verify_password("pw", new)  # argon2 hashes saved earlier still work


def _stored_hash(email):
    from app import database, models

    with database.SessionLocal() as db:
        return db.query(models.RegisteredUsers.password).filter(models.RegisteredUsers.email == email).scalar()


def _log_in(email, password=SEED_PASSWORD):
    return helpers.client().post("/api/v1/auth/login", json={"email": email, "password": password}).status_code


@requires_db
def test_login_upgrades_an_old_hash(fresh_db, scheme):
    scheme(-1)
    assert _stored_hash("bob@example.com").startswith("$5$")
    assert _log_in("bob@example.com") == 200
    assert _stored_hash("bob@example.com").startswith("$argon2id$")
    assert _log_in("bob@example.com") == 200
    assert _log_in("bob@example.com", "wrong") == 401


@requires_db
def test_short_column_keeps_sha256_crypt(fresh_db, scheme):
    scheme(77)
    assert _log_in("bob@example.com") == 200
    assert _stored_hash("bob@example.com").startswith("$5$")


@requires_db
def test_failed_upgrade_does_not_block_login(fresh_db, scheme, monkeypatch):
    from app.repositories import users

    def column_too_short(*args):
        raise RuntimeError("String or binary data would be truncated")

    scheme(-1)
    monkeypatch.setattr(users, "set_password_by_id", column_too_short)
    assert _log_in("bob@example.com") == 200
    assert _stored_hash("bob@example.com").startswith("$5$")


@requires_db
def test_startup_reads_the_column_length():
    from app import database
    from app.repositories import users
    from app.services import accounts

    with database.SessionLocal() as db:
        assert users.password_column_length(db) == -1  # the test tables are VARCHAR(max)
        before = passwords.uses_argon2()
        try:
            assert accounts.choose_password_scheme(db) is True
        finally:
            passwords.choose_scheme(None if before else 0)
