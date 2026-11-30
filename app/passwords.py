"""Password hashing and password-reset token hashing.

New password hashes are argon2id (argon2-cffi), when the database can hold
them. Nobody knows yet how long production's password columns are, so the
app checks at startup (choose_scheme) instead of assuming:

  - the columns hold an argon2 hash (about 97 characters, or no limit):
    new hashes are argon2id, and an old sha256_crypt hash is replaced with
    an argon2 one the next time its owner logs in (needs_rehash);
  - they are too short, or the check fails: new hashes stay sha256_crypt,
    exactly as before, and a warning is logged once at startup.

Either way every existing account keeps logging in: verify_password reads
both kinds of hash. passlib is only needed for the old kind and can go
once no sha256_crypt hashes remain.

Reset tokens are mailed to the user as-is but stored only as a SHA-256
digest, so someone who can read the table cannot use an open token.
"""
import base64
import hashlib
import logging

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from passlib.hash import sha256_crypt

logger = logging.getLogger(__name__)

_argon2 = PasswordHasher()
# Length of an argon2id hash with the settings above: the column must hold this.
ARGON2_HASH_LENGTH = len(_argon2.hash("length check"))

_use_argon2 = False  # until choose_scheme has seen the columns


def choose_scheme(column_length: int | None) -> bool:
    """Use argon2 for new hashes if a password column of this length can hold one.

    column_length is the shortest of the password columns: None or -1 means
    no limit (VARCHAR(max)). Returns whether argon2 is now in use.
    """
    global _use_argon2
    _use_argon2 = column_length is None or column_length < 0 or column_length >= ARGON2_HASH_LENGTH
    if not _use_argon2:
        logger.warning("Password columns hold %s characters; argon2 needs %s. New passwords stay sha256_crypt.",
                       column_length, ARGON2_HASH_LENGTH)
    return _use_argon2


def uses_argon2() -> bool:
    return _use_argon2


def hash_password(password: str) -> str:
    return _argon2.hash(password) if _use_argon2 else sha256_crypt.hash(password)


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    if stored.startswith("$argon2"):
        try:
            return _argon2.verify(stored, password)
        except (VerificationError, InvalidHashError):
            return False
    try:
        return sha256_crypt.verify(password, stored)
    except ValueError:  # neither kind of hash
        return False


def needs_rehash(stored: str) -> bool:
    """True when a correct password's stored hash should be replaced:
    it is sha256_crypt (or older argon2 settings) and argon2 is in use."""
    if not _use_argon2:
        return False
    return not stored.startswith("$argon2") or _argon2.check_needs_rehash(stored)


def hash_reset_token(token: str) -> str:
    """SHA-256 of the token, URL-safe base64 without padding.

    43 characters, the same length as the secrets.token_urlsafe(32) tokens
    the table held before, so the column needs no change.
    """
    digest = hashlib.sha256(token.encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
