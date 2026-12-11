"""Site-level routes: ads.txt, sitemap.xml, and the contact form."""
from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import FileResponse

from app.config import ADS_TXT_PATH, SITEMAP_STUDENTS_XML_PATH, SITEMAP_XML_PATH
from app.dependencies import OLD_PATH
from app.hosts import is_sgo_site
from app.schemas import ContactMessage, Message
from app.services.emailer import send_contact_email
from app.utils import verify_recaptcha

router = APIRouter()

# 1. Route for ads.txt (media_type='text/plain')
@router.get("/ads.txt", include_in_schema=False)
def get_ads_txt():
    """Serves ads.txt from the static folder at the root URL."""
    return FileResponse(ADS_TXT_PATH, media_type='text/plain')


@router.get("/sitemap.xml", include_in_schema=False)
def get_sitemap_xml(request: Request):
    """Each domain has its own sitemap (Google only accepts a sitemap's URLs on the
    site it was submitted for): helpstudents.net -> sitemap_students.xml."""
    path = SITEMAP_STUDENTS_XML_PATH if is_sgo_site(request) else SITEMAP_XML_PATH
    return FileResponse(path, media_type="application/xml")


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
