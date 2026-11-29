"""Site-level routes: ads.txt, sitemap.xml, the homepage redirect, and the contact form."""
import logging
import bleach
from fastapi import APIRouter, Form, HTTPException
from fastapi.responses import FileResponse, RedirectResponse

from app.config import ADS_TXT_PATH, SITEMAP_XML_PATH
from app.services.emailer import send_contact_email
from app.utils import verify_recaptcha

logger = logging.getLogger(__name__)
router = APIRouter()

# 1. Route for ads.txt (media_type='text/plain')
@router.get("/ads.txt", include_in_schema=False)
async def get_ads_txt():
    """Serves ads.txt from the static folder at the root URL."""
    return FileResponse(ADS_TXT_PATH, media_type='text/plain')

# 2. Route for sitemap.xml (media_type='application/xml')
@router.get("/sitemap.xml", include_in_schema=False)
async def get_sitemap_xml():
    """Serves sitemap.xml from the static folder at the root URL."""
    return FileResponse(SITEMAP_XML_PATH, media_type='application/xml')

## api used to send contact us email from /contact.html
@router.post('/api/contact_us/')
async def contact_us(name: str = Form(...), email: str = Form(...), subject: str = Form(...), message: str = Form(...), recaptcha_response: str = Form(...)):

    # reCAPTCHA verification
    is_valid = verify_recaptcha(recaptcha_response)
    if not is_valid:
        raise HTTPException(status_code=400, detail="Invalid reCAPTCHA")

    # clean the inputs before they go into the email
    clean_name = bleach.clean(name, tags=[], attributes={}, strip=True)
    clean_email = bleach.clean(email, tags=[], attributes={}, strip=True)
    clean_message = bleach.clean(message, tags=[], attributes={}, strip=True)
    clean_subject = bleach.clean(subject, tags=[], attributes={}, strip=True)

    send_contact_email(clean_name, clean_email, clean_subject, clean_message)
    return {"message": "Email sent successfully!"}

#homepage get
@router.get("/")
def read_root():
    return RedirectResponse("/pages/homepage.html")