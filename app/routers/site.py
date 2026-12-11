"""Site-level routes: ads.txt, robots.txt, sitemap.xml, and the contact form. (The pages are in pages.py.)"""
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse, Response
from sqlalchemy.orm import Session

from app.config import ADS_TXT_PATH, SITEMAP_STUDENTS_XML_PATH
from app.database import get_db
from app.dependencies import OLD_PATH
from app.hosts import SGO_SITE, is_sgo_site
from app.schemas import ContactMessage, Message
from app.services.emailer import send_contact_email
from app.services import sitemap
from app.utils import site_url, verify_recaptcha

router = APIRouter()

# Pages search engines should leave out: private, or not useful on their own.
ROBOTS_DISALLOW = ["/internal/", "/account/", "/admin", "/validation", "/forum/new", "/reset-password"]

# 1. Route for ads.txt (media_type='text/plain')
@router.get("/ads.txt", include_in_schema=False)
def get_ads_txt():
    """Serves ads.txt from the static folder at the root URL."""
    return FileResponse(ADS_TXT_PATH, media_type='text/plain')


@router.get("/robots.txt", include_in_schema=False)
def get_robots_txt(request: Request):
    """Used to fall into the partner catch-all and 404. /api/ stays crawlable:
    teacher photos are served from /api/v1/teachers/<url_id>/image."""
    if is_sgo_site(request):
        lines = ["User-agent: *", "Allow: /", "", f"Sitemap: {SGO_SITE}/sitemap.xml"]
    else:
        lines = ["User-agent: *", *(f"Disallow: {path}" for path in ROBOTS_DISALLOW), "", f"Sitemap: {site_url('/sitemap.xml')}"]
    return PlainTextResponse("\n".join(lines) + "\n")


@router.get("/sitemap.xml", include_in_schema=False)
def get_sitemap_xml(request: Request, db: Session = Depends(get_db)):
    """Each domain has its own sitemap (Google only accepts a sitemap's URLs on the
    site it was submitted for). helpteachers.net: built from the database, so every
    teacher page and forum post is listed (services/sitemap.py). helpstudents.net:
    static/sitemap_students.xml."""
    if is_sgo_site(request):
        return FileResponse(SITEMAP_STUDENTS_XML_PATH, media_type="application/xml")
    return Response(sitemap.build(db), media_type="application/xml")


def _send_contact(name: str, email: str, subject: str, message: str, recaptcha_response: str) -> None:
    if not verify_recaptcha(recaptcha_response):
        raise HTTPException(status_code=400, detail="Invalid reCAPTCHA")
    send_contact_email(name, email, subject, message)

## api used to send contact us email from /contact.html
@router.post('/api/contact_us/', dependencies=[OLD_PATH])
def contact_us(name: str = Form(...), email: str = Form(...), subject: str = Form(...), message: str = Form(...), recaptcha_response: str = Form(...)):
    _send_contact(name, email, subject, message, recaptcha_response)
    return {"message": "Email sent successfully!"}

@router.post("/api/v1/contact", response_model=Message)
def contact(body: ContactMessage):
    _send_contact(body.name, body.email, body.subject, body.message, body.recaptcha_response)
    return {"message": "Email sent successfully!"}
