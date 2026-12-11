"""Teacher profiles: creating one, and the rules for each field a teacher edits."""

import hashlib
import re
import secrets
from urllib.parse import urlsplit

import puremagic
from sqlalchemy.orm import Session

from app.config import MAX_FILE_SIZE
from app.dependencies import CurrentUser
from app.repositories import teachers, users
from app.services.errors import Conflict, Invalid, NotFound

AMAZON_TAG = "tag=h0mer00mher0-20"
# Hosts a wishlist link may point at: Amazon and Amazon's own short links.
WISHLIST_HOSTS = ("amazon.com", "a.co", "amzn.to")
IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
URL_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{3,50}$")


def wishlist_link(wishlist: str) -> str:
    """The teacher's Amazon link with the site's associate tag added.

    Only http(s) links to Amazon: the page puts this in an <a href> that sends
    donors to it, so it must not point at another site, and a "javascript:"
    link there would run the teacher's script for whoever clicks it. Amazon's
    "invite" links are refused too: they make the visitor sign in and offer
    them editing rights on the teacher's list.
    (The template checks the scheme too, for rows saved before this rule.)"""
    wishlist = wishlist.strip()
    try:
        parts = urlsplit(wishlist)
        host = (parts.hostname or "").lower()
        ok = parts.scheme.lower() in ("https", "http") and not parts.username and parts.port is None
    except ValueError:  # a malformed address, e.g. a bad port
        ok = False
    if not ok or not any(host == allowed or host.endswith("." + allowed) for allowed in WISHLIST_HOSTS):
        raise Invalid("Please use your Amazon wishlist link (it starts with https://www.amazon.com/).")
    if "/invite" in parts.path.lower() or "/collab" in parts.path.lower():
        # An "invite" link asks whoever opens it to sign in and edit the list with the teacher.
        raise Invalid("That is an invite link, which lets others edit your list. In Amazon, use Send list to others, then View only, and paste that link.")
    return wishlist + ("&" if parts.query else "?") + AMAZON_TAG


def _new_url_id(db: Session, email: str) -> str:
    """email's local part plus a random number, retried until unused."""
    first_part = email.split("@")[0]
    while True:
        candidate = f"{first_part}{secrets.randbelow(9999)}"
        if not teachers.url_id_taken(db, candidate):
            return candidate


def create(db: Session, user: CurrentUser, email: str, *, name, state, county, district, school, about_me, wishlist) -> bool:
    """Create the user's teacher page. One page per user, except admins.

    Returns False (and changes nothing) when the user already made one.
    """
    if users.create_count(db, user.id) != 0 and user.role != "admin":
        return False
    teachers.create(
        db, name=name, state=state, county=county, district=district, school=school,
        regUserID=user.id, about_me=about_me, wishlist_url=wishlist_link(wishlist),
        url_id=_new_url_id(db, email),
    )
    users.increment_create_count(db, user.id)
    db.commit()
    return True


def update(db: Session, user_id: int, **fields) -> None:
    """Change fields on the user's teacher page (about_me, name, school, ...)."""
    teachers.update_for_user(db, user_id, **fields)
    db.commit()


def set_wishlist(db: Session, user_id: int, wishlist: str) -> None:
    update(db, user_id, wishlist_url=wishlist_link(wishlist))


def set_url_id(db: Session, user_id: int, url_id: str) -> None:
    if not URL_ID_PATTERN.match(url_id):
        raise Invalid("URL ID may only contain letters, numbers, hyphens, and underscores (3–50 characters).")
    if teachers.url_id_taken(db, url_id):
        raise Conflict("URL ID already in use.")
    update(db, user_id, url_id=url_id)


def check_image_size(size: int | None) -> None:
    if size > MAX_FILE_SIZE:
        raise Invalid("File size exceeds the allowed limit")


def set_image(db: Session, user_id: int, image_bytes: bytes) -> None:
    """Store a profile photo, checked by its file signature (not the
    client's content type). puremagic.magic_string returns matches best
    first; empty or unreadable input raises PureError/ValueError."""
    try:
        results = puremagic.magic_string(image_bytes)
    except (puremagic.PureError, ValueError):
        results = []
    if (results[0].mime_type if results else None) not in IMAGE_TYPES:
        raise Invalid("Invalid file type. Only JPEG, PNG, GIF, and WebP are allowed.")
    update(db, user_id, image_data=image_bytes)


def get_own(db: Session, user_id: int):
    teacher = teachers.get_by_user_id(db, user_id)
    if not teacher:
        raise NotFound("Your account does not have a teacher page yet.")
    return teacher


def change(db: Session, user_id: int, changes: dict) -> None:
    """Apply the fields that were sent (PATCH /api/v1/me/teacher-profile).

    wishlist gets the associate tag; url_id is checked for format and clashes.
    """
    get_own(db, user_id)
    changes = {k: v for k, v in changes.items() if v is not None}
    if "url_id" in changes:
        set_url_id(db, user_id, changes.pop("url_id"))
    if "wishlist" in changes:
        changes["wishlist_url"] = wishlist_link(changes.pop("wishlist"))
    if changes:
        update(db, user_id, **changes)


def photo(db: Session, url_id: str) -> tuple[bytes, str, str]:
    """(image bytes, media type, ETag) for a teacher's photo; 404 if none."""
    teacher = teachers.get_by_url_id(db, url_id)
    if not teacher or not teacher.image_data:
        raise NotFound("No photo for this teacher.")
    data = teacher.image_data
    try:
        found = puremagic.magic_string(data)
        media_type = found[0].mime_type if found and found[0].mime_type in IMAGE_TYPES else "application/octet-stream"
    except (puremagic.PureError, ValueError):
        media_type = "application/octet-stream"
    return data, media_type, '"' + hashlib.sha256(data).hexdigest()[:32] + '"'
