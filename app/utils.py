"""Small general-purpose helpers: links to the site, reCAPTCHA verification and model serialization."""
import logging
import re

import requests

from app.config import settings

logger = logging.getLogger(__name__)


def site_url(path: str) -> str:
    """Full https link to a page on the site, e.g. site_url("/pages/login.html")."""
    return f"{settings.base_url}{path}"


def slug(text: str, max_length: int = 60) -> str:
    """Lowercase words joined by hyphens, for readable links: "St. Mary's School" -> "st-mary-s-school"."""
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:max_length].rstrip("-")


def school_path(school_id: int, school_name: str) -> str:
    """A school page's address: the id finds the school, the name is for people and search engines."""
    name = slug(school_name)
    return f"/schools/{school_id}-{name}" if name else f"/schools/{school_id}"


def teacher_url(url_id: str) -> str:
    """The public, shareable link to a teacher's page."""
    return site_url(f"/teacher/{url_id}")


# Seconds to wait for Google before giving up. Without a timeout a slow answer
# from Google held the register or contact request open indefinitely.
RECAPTCHA_TIMEOUT = 5

def verify_recaptcha(recaptcha_response: str) -> bool:
    """Verifies the reCAPTCHA response with Google's servers.

    If Google can't be reached in time (or answers with something unexpected),
    this logs why and returns False, so the form gets its usual
    "reCAPTCHA verification failed, please try again" answer instead of a 500.
    """
    url = "https://www.google.com/recaptcha/api/siteverify"
    params = {"secret": settings.server_key_captcha, "response": recaptcha_response}
    try:
        response = requests.post(url, params=params, timeout=RECAPTCHA_TIMEOUT)
        return bool(response.json()["success"])
    except (requests.RequestException, ValueError, KeyError) as e:
        logger.warning(f"reCAPTCHA check could not complete: {e!r}")
        return False

def model_to_dict(model, exclude=("password", "image_data")):
    """Converts a SQLAlchemy model instance to a dictionary, handling dates for JSON serialization.
    Sensitive/binary columns are left out by default."""
    data = {}
    for column in model.__table__.columns:
        if column.name in exclude:
            continue
        value = getattr(model, column.name)
        # Convert datetime objects to ISO format string
        if hasattr(value, 'isoformat'):
            data[column.name] = value.isoformat()
        else:
            data[column.name] = value
    return data