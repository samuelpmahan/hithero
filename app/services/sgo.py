"""Shared SGO rules: allowed values, input cleaning, and proof-of-income file checks."""
import math
import os
import re
from decimal import Decimal, ROUND_HALF_UP

STATUS_PENDING = "pending"
STATUS_APPROVED = "approved"
STATUS_FULFILLED = "fulfilled"
STATUSES = (STATUS_PENDING, STATUS_APPROVED, STATUS_FULFILLED)

GRADES = ("Kindergarten",) + tuple(str(n) for n in range(1, 13))
HARDWARE_TYPES = ("Chromebook", "Windows Laptop", "Internet Hotspot")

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
    if not _NAME_CHARS.match(value) or not any(c.isalpha() for c in value):
        raise ValueError(f"{label} may only contain letters, spaces, hyphens, apostrophes, periods, and commas.")
    # A typographic apostrophe displays the same but can't break the admin page's buttons.
    return value.replace("'", "\u2019")


def clean_address(value, label, max_len):
    value = _squash(value)
    if not 1 <= len(value) <= max_len:
        raise ValueError(f"{label} must be between 1 and {max_len} characters.")
    if not _ADDRESS_CHARS.match(value):
        raise ValueError(f"{label} contains characters that are not allowed.")
    return value


def clean_reference(value, label, max_len=100):
    """Vendor name, order number, tracking number."""
    value = _squash(value)
    if not 1 <= len(value) <= max_len:
        raise ValueError(f"{label} must be between 1 and {max_len} characters.")
    if not _REFERENCE_CHARS.match(value):
        raise ValueError(f"{label} contains characters that are not allowed.")
    return value


def clean_email(value):
    value = _squash(value).lower()
    if len(value) > 254 or not _EMAIL.match(value):
        raise ValueError("Please enter a valid email address.")
    return value


def clean_phone(value):
    value = _squash(value)
    if not _PHONE.match(value):
        raise ValueError("Please enter a valid phone number.")
    return value


def clean_zip(value):
    value = _squash(value)
    if not _ZIP.match(value):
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