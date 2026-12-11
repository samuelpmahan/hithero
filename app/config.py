"""Central configuration: every setting the app reads, plus constants shared across the app.

Settings come from environment variables, or from a .env file for local runs.
They are read once, when this module is imported, into one typed `settings`
object. A missing required setting (SECRET_KEY or a database value) stops the
app at startup and names the variable, instead of failing mid-request later.

Use it anywhere with:  from app.config import settings
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Names are case-insensitive: SECRET_KEY and secret_key are the same setting.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Sessions
    secret_key: str

    # Database
    database_server: str
    database_name: str
    database_uid: str
    database_password: str
    database_port: int = 1433
    database_driver: str = "ODBC Driver 18 for SQL Server"
    # Extra ODBC connection options as JSON, e.g. {"TrustServerCertificate": "yes"}
    database_options: dict[str, str] = {}

    # Azure Communication Services email
    azure_email_connection_string: str | None = None
    azure_email_sender: str | None = None

    # reCAPTCHA server key
    server_key_captcha: str | None = None

    # Shared secrets for the cron job endpoints and admin-only actions
    internal_job_secret: str | None = None
    admin_secret: str | None = None

    # Public site
    # Every link the app writes (emails, share links) starts with this; see utils.site_url
    base_url: str = "https://www.helpteachers.net"
    # Both domains are served by this app (see hosts.py)
    # helpstudents.net is not here on purpose: its pages call the API on their own
    # domain, and it must not read teacher-site answers from the browser (hosts.py).
    cors_origins: list[str] = ["https://www.helpteachers.net", "https://helpteachers.net"]


settings = Settings()

###content cleanup and formatting for forum
ALLOWED_TAGS = ["b", "i", "em", "strong", "a", "p", "br"]
ALLOWED_ATTRS = {"a": ["href"]}

BASE_STATIC_DIR = "static"

ADS_TXT_PATH = f"{BASE_STATIC_DIR}/ads.txt"
SITEMAP_XML_PATH = f"{BASE_STATIC_DIR}/sitemap.xml"                      # helpteachers.net
SITEMAP_STUDENTS_XML_PATH = f"{BASE_STATIC_DIR}/sitemap_students.xml"    # helpstudents.net

# --- Configuration for Promotional Images Mapping ---
PROMO_IMAGE_MAPPING = {
    "seattlewolf": "images/partners/1007TheWolf.png",
    "livefree": "images/partners/965CountryColor.png",
    "basecamp": "images/partners/BaseCamp.png",
    "coastal": "images/partners/Coastal.png"
}

# Maximum allowed file size in bytes (e.g., 1MB)
MAX_FILE_SIZE = 1 * 1024 * 1024
