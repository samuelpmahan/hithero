"""Password hashing and password-reset token hashing.

Passwords keep the sha256_crypt hashes the site has always used (passlib),
so every existing account still logs in. Moving to argon2 is a separate
decision for later; when it happens, only this file changes.

Reset tokens are mailed to the user as-is but stored only as a SHA-256
digest, so someone who can read the table cannot use an open token.
"""
import base64
import hashlib

from passlib.hash import sha256_crypt


def hash_password(password: str) -> str:
    return sha256_crypt.hash(password)


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    try:
        return sha256_crypt.verify(password, stored)
    except ValueError:  # not a sha256_crypt hash
        return False


def hash_reset_token(token: str) -> str:
    """SHA-256 of the token, URL-safe base64 without padding.

    43 characters, the same length as the secrets.token_urlsafe(32) tokens
    the table held before, so the column needs no change.
    """
    digest = hashlib.sha256(token.encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
