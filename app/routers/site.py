"""Site-level routes: ads.txt, robots.txt, sitemap.xml, the homepage redirect, and the contact form."""
import bleach
from fastapi import APIRouter, Form, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse

from app.config import ADS_TXT_PATH, SITEMAP_XML_PATH
from app.dependencies import OLD_PATH
from app.schemas import ContactMessage, Message
from app.services.emailer import send_contact_email
from app.utils import site_url, verify_recaptcha

router = APIRouter()

# Pages search engines should leave out: private, or not useful on their own.
ROBOTS_DISALLOW = [
    "/internal/",
    "/pages/admin.html",
    "/pages/validation.html",
    "/pages/edit_teacher.html",
    "/pages/create.html",
    "/pages/create_post.html",
    "/pages/update_password.html",
    "/pages/reset_password.html",
    "/pages/sgo_admin.html",
    "/pages/403.html",
    "/pages/404.html",
]

# 1. Route for ads.txt (media_type='text/plain')
@router.get("/ads.txt", include_in_schema=False)
def get_ads_txt():
    """Serves ads.txt from the static folder at the root URL."""
    return FileResponse(ADS_TXT_PATH, media_type='text/plain')

@router.get("/robots.txt", include_in_schema=False)
def get_robots_txt():
    """Used to fall into the partner catch-all and 404. /api/ stays crawlable:
    pages still load their content from it until they are server-rendered."""
    lines = ["User-agent: *", *(f"Disallow: {path}" for path in ROBOTS_DISALLOW), "", f"Sitemap: {site_url('/sitemap.xml')}"]
    return PlainTextResponse("\n".join(lines) + "\n")

# 2. Route for sitemap.xml (media_type='application/xml')
@router.get("/sitemap.xml", include_in_schema=False)
def get_sitemap_xml():
    """Serves sitemap.xml from the static folder at the root URL."""
    return FileResponse(SITEMAP_XML_PATH, media_type='application/xml')


def _send_contact(name: str, email: str, subject: str, message: str, recaptcha_response: str) -> None:
    if not verify_recaptcha(recaptcha_response):
        raise HTTPException(status_code=400, detail="Invalid reCAPTCHA")
    # Strip any HTML before the values go into the email.
    clean = [bleach.clean(v, tags=[], attributes={}, strip=True) for v in (name, email, subject, message)]
    send_contact_email(*clean)

## api used to send contact us email from /contact.html
@router.post('/api/contact_us/', dependencies=[OLD_PATH])
def contact_us(name: str = Form(...), email: str = Form(...), subject: str = Form(...), message: str = Form(...), recaptcha_response: str = Form(...)):
    _send_contact(name, email, subject, message, recaptcha_response)
    return {"message": "Email sent successfully!"}

@router.post("/api/v1/contact", response_model=Message)
def contact(body: ContactMessage):
    _send_contact(body.name, body.email, body.subject, body.message, body.recaptcha_response)
    return {"message": "Email sent successfully!"}

#homepage get
@router.get("/")
def read_root():
    return RedirectResponse("/pages/homepage.html")
