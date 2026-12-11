"""Promo routes. Includes the catch-all /{token} route, so this router must be registered LAST."""
import os
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from app.config import BASE_STATIC_DIR, PROMO_IMAGE_MAPPING

router = APIRouter()

# --- Modified API Endpoint for Promotional Items ---
@router.get("/{token}", response_class=HTMLResponse)
def get_promotional_page_with_hero(request: Request, token: str):
    """
    Sets a session variable with the promo token and redirects to the homepage.
    The homepage's JavaScript will then pick up this token and display the promo hero.
    Any token that is not in PROMO_IMAGE_MAPPING (or whose image file is missing) is a 404.
    """
    relative_image_path = PROMO_IMAGE_MAPPING.get(token.lower())
    if not relative_image_path:
        raise HTTPException(status_code=404, detail="Promotional image not found.")

    if not os.path.exists(os.path.join(BASE_STATIC_DIR, relative_image_path)):
        raise HTTPException(status_code=404, detail=f"Image for token '{token}' not found.")

    # Store the actual static URL of the image in the session
    request.session["promo_image_url"] = f"/static/{relative_image_path}"
    request.session["promo_title"] = "Working together to serve our communities!" # Example title

    # Redirect to the homepage
    # The homepage draws the partner banner from ?partner= (the session values above stay
    # for anything still calling /promo/get_promo_info/).
    return RedirectResponse(url=f"/?partner={token.lower()}")

# --- API to get promo info (called by JavaScript) ---
@router.get("/promo/get_promo_info/")
def get_promo_info(request: Request):
    promo_info = {
        "promo_image_url": request.session.pop("promo_image_url", None), # Pop to clear after use
        "promo_title": request.session.pop("promo_title", None),
    }
    # Clear the session variables after they are fetched
    return JSONResponse(content=promo_info)
