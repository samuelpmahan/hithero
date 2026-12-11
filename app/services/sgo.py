"""Shared SGO rules: allowed values, input cleaning, and proof-of-income file checks."""
import math
import os
import re
from decimal import Decimal, ROUND_HALF_UP
from enum import StrEnum


# Each list of allowed values is one enum, the single place it is written down. StrEnum members
# are plain strings ("pending" == ApplicationStatus.PENDING), so the database and JSON see the same text.
# The form's <option> values must equal these exactly: tests/test_hotfix.py compares them both ways.
class ApplicationStatus(StrEnum):
    """An application's status: pending -> approved -> fulfilled, or pending -> rejected."""
    PENDING = "pending"
    APPROVED = "approved"
    FULFILLED = "fulfilled"
    REJECTED = "rejected"


class HardwareType(StrEnum):
    """The hardware_type <select> on pages/sgo_apply.html (it changed on Dec 5 and the old
    server list didn't, so every application was rejected)."""
    LAPTOP = "Laptop"
    TABLET = "Tablet"
    CALCULATOR = "Calculator"


class K12Grade(StrEnum):
    """The student_grade <select> on pages/sgo_apply.html."""
    KINDERGARTEN = "Kindergarten"
    G1 = "1"
    G2 = "2"
    G3 = "3"
    G4 = "4"
    G5 = "5"
    G6 = "6"
    G7 = "7"
    G8 = "8"
    G9 = "9"
    G10 = "10"
    G11 = "11"
    G12 = "12"


# The names the routes already use, so nothing else had to change.
STATUS_PENDING, STATUS_APPROVED, STATUS_FULFILLED, STATUS_REJECTED = ApplicationStatus
STATUSES = tuple(ApplicationStatus)
GRADES = tuple(K12Grade)
HARDWARE_TYPES = tuple(HardwareType)

MAX_HOUSEHOLD_SIZE = 6                      # the form's last option is "6+"
MAX_ANNUAL_INCOME = Decimal("10000000")
MAX_HARDWARE_COST = Decimal("5000")
MAX_PROOF_BYTES = 5 * 1024 * 1024           # 5 MB

# Names are placed inside onclick="..." handlers on the admin page, so only plain name
# characters are allowed (no parentheses, quotes other than apostrophes, semicolons, etc.).
_NAME_CHARS = re.compile(r"^(?:[^\W\d_]|[ .,'\u2019-])+$")
_ADDRESS_CHARS = re.compile(r"^[\w .,#'\u2019/&-]+$")
_REFERENCE_CHARS = re.compile(r"^[\w .,#/&:-]+$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE = re.compile(r"^[0-9 ()+.x-]{7,25}$")
_ZIP = re.compile(r"^\d{5}(?:-\d{4})?$")

_EXTENSIONS = {"application/pdf": ".pdf", "image/png": ".png", "image/jpeg": ".jpg"}


def _squash(value):
    return " ".join(str(value or "").split())


def clean_name(value, label):
    value = _squash(value)
    if not 2 <= len(value) <= 100:
        raise ValueError(f"{label} must be between 2 and 100 characters.")
    if not _NAME_CHARS.fullmatch(value) or not any(c.isalpha() for c in value):
        raise ValueError(f"{label} may only contain letters, spaces, hyphens, apostrophes, periods, and commas.")
    # A typographic apostrophe displays the same but can't break the admin page's buttons.
    return value.replace("'", "\u2019")


def clean_address(value, label, max_len):
    value = _squash(value)
    if not 1 <= len(value) <= max_len:
        raise ValueError(f"{label} must be between 1 and {max_len} characters.")
    if not _ADDRESS_CHARS.fullmatch(value):
        raise ValueError(f"{label} contains characters that are not allowed.")
    return value


def clean_reference(value, label, max_len=100):
    """Vendor name, order number, tracking number."""
    value = _squash(value)
    if not 1 <= len(value) <= max_len:
        raise ValueError(f"{label} must be between 1 and {max_len} characters.")
    if not _REFERENCE_CHARS.fullmatch(value):
        raise ValueError(f"{label} contains characters that are not allowed.")
    return value


def clean_email(value):
    value = _squash(value).lower()
    if len(value) > 254 or not _EMAIL.fullmatch(value):
        raise ValueError("Please enter a valid email address.")
    return value


def clean_phone(value):
    value = _squash(value)
    # a real phone number has at least 10 digits (the pattern alone also accepted things like "()()()()")
    if not _PHONE.fullmatch(value) or sum(c.isdigit() for c in value) < 10:
        raise ValueError("Please enter a valid phone number.")
    return value


def clean_zip(value):
    value = _squash(value)
    if not _ZIP.fullmatch(value):
        raise ValueError("Please enter a valid 5-digit ZIP code.")
    return value


def to_money(value, label, maximum, minimum=Decimal("0")):
    """Converts a number to an exact 2-decimal amount and range-checks it."""
    try:
        if value is None or not math.isfinite(float(value)):
            raise ValueError
        amount = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (ValueError, ArithmeticError):
        raise ValueError(f"{label} is not a valid amount.")
    if amount < minimum or amount > maximum:
        raise ValueError(f"{label} must be between ${minimum:,.2f} and ${maximum:,.2f}.")
    return amount


def sniff_document_type(data):
    """Identifies the file by its first bytes (never by its name). Returns a content type or None."""
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    return None


def safe_filename(original, content_type):
    """A harmless filename: cleaned stem plus an extension chosen from the detected type."""
    base = os.path.basename((original or "").replace("\\", "/"))
    stem = re.sub(r"[^A-Za-z0-9._ -]", "", os.path.splitext(base)[0]).strip(" .")[:80]
    return (stem or "proof-of-income") + _EXTENSIONS[content_type]