"""Partner promo links (S-3).

A partner shares www.helpteachers.net/partners/<slug>; the homepage then shows
their banner. The slugs and images are PROMO_IMAGE_MAPPING in config.py.

Partner links used to be a catch-all /{token} at the site root, which swallowed
every unknown one-segment path (robots.txt among them). The four existing
slugs still work as 301 redirects to /partners/<slug>.
"""
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse

from app.config import PROMO_IMAGE_MAPPING
from app.dependencies import OLD_PATH
from app.schemas import PartnerPromo

router = APIRouter()

PROMO_TITLE = "Working together to serve our communities!"


def _promo(slug: str) -> dict:
    image = PROMO_IMAGE_MAPPING.get(slug.lower())
    if not image:
        raise HTTPException(status_code=404, detail="No partner with that link.")
    return {"slug": slug.lower(), "image_url": f"/static/{image}", "title": PROMO_TITLE}


@router.get("/partners/{slug}")
def partner_link(slug: str, request: Request):
    """Open the homepage with this partner's banner."""
    promo = _promo(slug)
    # The homepage still reads the banner from the session (get_promo_info);
    # with the homepage template it will come from the URL instead.
    request.session["promo_image_url"] = promo["image_url"]
    request.session["promo_title"] = promo["title"]
    return RedirectResponse(url="/pages/homepage.html")


@router.get("/api/v1/partners/{slug}", response_model=PartnerPromo)
def partner(slug: str):
    return _promo(slug)


def _old_partner_link(slug: str):
    def old_partner_link():
        return RedirectResponse(url=f"/partners/{slug}", status_code=301)
    return old_partner_link


for _slug in PROMO_IMAGE_MAPPING:
    router.add_api_route(f"/{_slug}", _old_partner_link(_slug), methods=["GET"], include_in_schema=False)


# --- API to get promo info (called by JavaScript) ---
@router.get("/promo/get_promo_info/", dependencies=[OLD_PATH])
def get_promo_info(request: Request):
    promo_info = {
        "promo_image_url": request.session.pop("promo_image_url", None), # Pop to clear after use
        "promo_title": request.session.pop("promo_title", None),
    }
    # Clear the session variables after they are fetched
    return JSONResponse(content=promo_info)
