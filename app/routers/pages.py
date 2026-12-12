"""The site's pages, rendered from app/templates (FE3).

Each page is a Jinja2 template that extends templates/base.html; its script,
if any, is static/js/pages/<page>.js and talks to /api/v1 through api.js.

Pages that need a login send visitors to /login?next=... first; pages for one
role answer the 403 page to everyone else. The old /pages/*.html addresses
answer 301 to the new ones (see OLD_PAGES). Only the SGO pages are still
served from pages/ (pages/sgo_*.html, for helpstudents.net) until they become
templates too.
"""
import datetime
import hashlib
import os
import re

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.config import PROMO_IMAGE_MAPPING
from app.database import get_db
from app.dependencies import CurrentUser, current_user
from app.repositories import forum as forum_repo
from app.repositories import schools
from app.repositories import teachers
from app.services.sharing import family_message, qr_svg
from app.services.teachers import region_image
from app.utils import school_path, site_url, teacher_url

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")
# True once the deploy workflow has built the stylesheet (FE3-7); base.html
# falls back to the Tailwind CDN script when it hasn't.
templates.env.globals["tailwind_built"] = os.path.exists("static/css/site.css")
NAV_LINKS = [("/", "Home"), ("/donate", "Donate"), ("/register", "Sign Up"),
             ("/about", "About"), ("/contact", "Contact"), ("/partners", "Partners")]
PROMO_TITLE = "Working together to serve our communities!"


def current_year() -> int:
    """The footer's copyright year (tests pin it, so saved pages don't change on Jan 1)."""
    return datetime.date.today().year


def render(request: Request, page: str, user: CurrentUser | None, status_code: int = 200, **context):
    return templates.TemplateResponse(
        request, f"pages/{page}.html",
        {"user": user, "nav_links": NAV_LINKS, "current_year": current_year(), **context}, status_code=status_code,
    )


def _login_first(request: Request) -> RedirectResponse:
    return RedirectResponse(url=f"/login?next={request.url.path}", status_code=303)


def _guarded(request: Request, page: str, user: CurrentUser | None, roles: tuple[str, ...] | None = None, **context):
    """Render a private page: log in first, then check the role (403 page otherwise)."""
    if user is None:
        return _login_first(request)
    if roles and user.role not in roles:
        return render(request, "403", user, status_code=403)
    return render(request, page, user, noindex=True, **context)


def _card(teacher) -> dict:
    return {
        "url_id": teacher.url_id, "name": teacher.name, "school": teacher.school,
        "county": teacher.county, "state": teacher.state,
        "image_url": f"/api/v1/teachers/{teacher.url_id}/image" if teacher.image_data else None,
        "wishlist_url": teacher.wishlist_url,
    }


# --- Public pages ---------------------------------------------------------------

@router.get("/")
def homepage(request: Request, partner: str | None = None, user=Depends(current_user), db: Session = Depends(get_db)):
    """Teacher of the Day is drawn here, not fetched; ?partner=<slug> shows that partner's banner."""
    featured = teachers.latest_teacher_of_the_day(db)
    image = PROMO_IMAGE_MAPPING.get((partner or "").lower())
    promo = {"image_url": f"/static/{image}", "title": PROMO_TITLE} if image else None
    return render(request, "homepage", user, featured=featured and _card(featured), promo=promo)


@router.get("/donate")
def donate(request: Request, user=Depends(current_user)):
    return render(request, "index", user)


@router.get("/about")
def about(request: Request, user=Depends(current_user)):
    return render(request, "about", user)


@router.get("/contact")
def contact(request: Request, user=Depends(current_user)):
    return render(request, "contact", user)


@router.get("/partners")
def partners(request: Request, user=Depends(current_user)):
    return render(request, "partners", user)


@router.get("/terms")
def terms(request: Request, user=Depends(current_user)):
    return render(request, "terms_conditions", user)


@router.get("/wishlist-setup")
def wishlist_setup(request: Request, user=Depends(current_user)):
    return render(request, "wishlist_setup", user)


@router.get("/login")
def login(request: Request, user=Depends(current_user)):
    return render(request, "login", user)


@router.get("/register")
def register(request: Request, user=Depends(current_user)):
    return render(request, "register", user)


@router.get("/forgot-password")
def forgot_password(request: Request, user=Depends(current_user)):
    return render(request, "forgot", user)


@router.get("/reset-password")
def reset_password(request: Request, user=Depends(current_user)):
    return render(request, "reset_password", user, noindex=True)


@router.get("/forum")
def forum(request: Request, user=Depends(current_user)):
    return render(request, "forum", user)


@router.get("/forum/posts/{post_id}")
def forum_post(post_id: int, request: Request, user=Depends(current_user), db: Session = Depends(get_db)):
    post = forum_repo.get_post(db, post_id)
    if post is None:
        return render(request, "404", user, status_code=404)
    return render(request, "post", user, post=post)


@router.get("/teacher/{url_id}")
def teacher_page(url_id: str, request: Request, user=Depends(current_user), db: Session = Depends(get_db)):
    """FE3-2: the teacher page, drawn by the server from the url_id alone (no session, no redirect),
    so shared links, search engines and two tabs all see the right teacher."""
    teacher = teachers.get_by_url_id(db, url_id)
    if not teacher:
        return render(request, "404", user, status_code=404)
    return render(
        request, "teacher", user, teacher=teacher,
        # ?v= changes with the photo, so a new upload shows at once despite the image's cache time.
        image_url=(f"/api/v1/teachers/{teacher.url_id}/image?v={hashlib.sha256(teacher.image_data).hexdigest()[:8]}"
                   if teacher.image_data else "/static/images/apple.jpg"),
        region_image=region_image(teacher.state), share_url=teacher_url(teacher.url_id),
        can_edit=user is not None and teacher.regUserID == user.id,
        # The owner's share kit: a note to paste into parent groups, and ?welcome=1 right after creating the page.
        family_message=family_message(teacher.name, teacher.school, teacher_url(teacher.url_id)),
        welcome=request.query_params.get("welcome") == "1",
        school_path=_school_path_of(db, teacher),
    )


def _school_path_of(db: Session, teacher) -> str | None:
    school_id = schools.id_for(db, teacher.state, teacher.county, teacher.district, teacher.school)
    return school_path(school_id, teacher.school) if school_id else None


@router.get("/schools/{school_ref}")
def school_page(school_ref: str, request: Request, user=Depends(current_user), db: Session = Depends(get_db)):
    """A school's page: every teacher there, each with their wishlist button.

    The address is /schools/<id>-<name>. Only the id is used to find the school;
    the name part is for people and search engines. Any other spelling (old
    name, no name, wrong case) answers 301 to the canonical address, so links
    keep working when a school is renamed and search engines see one URL."""
    school_id = re.match(r"[0-9]{1,9}(?![0-9])", school_ref)
    school = schools.get(db, int(school_id[0])) if school_id else None
    if school is None:
        return render(request, "404", user, status_code=404)
    canonical = school_path(school.id, school.school_name)
    if request.url.path != canonical:
        return RedirectResponse(url=canonical, status_code=301)
    rows = teachers.cards(db, school.state, school.county, school.district, school.school_name)
    cards = sorted(({"url_id": r.url_id, "name": r.name, "wishlist_url": r.wishlist_url,
                     "image_url": f"/api/v1/teachers/{r.url_id}/image" if r.has_image else None}
                    for r in rows if r.url_id), key=lambda card: card["name"].lower())
    return render(request, "school", user, school=school, teachers=cards, canonical_url=site_url(canonical),
                  # A school with no teacher pages yet is a thin page: keep it out of search results.
                  noindex=not cards)


@router.get("/teacher/{url_id}/qr.svg")
def teacher_qr_code(url_id: str, db: Session = Depends(get_db)):
    """A QR code of the teacher's page link, for flyers, newsletters and slides."""
    teacher = teachers.get_by_url_id(db, url_id)
    if not teacher:
        return Response(status_code=404)
    return Response(qr_svg(teacher_url(teacher.url_id)), media_type="image/svg+xml",
                    headers={"Cache-Control": "public, max-age=86400"})


@router.get("/teacher/{url_id}/flyer")
def teacher_flyer(url_id: str, request: Request, user=Depends(current_user), db: Session = Depends(get_db)):
    """A one-page flyer to print for back-to-school night or the class newsletter: name, school
    and a QR code to the teacher's page (never a tagged Amazon link: Amazon forbids those offline)."""
    teacher = teachers.get_by_url_id(db, url_id)
    if not teacher:
        return render(request, "404", user, status_code=404)
    return render(request, "flyer", user, teacher=teacher, share_url=teacher_url(teacher.url_id), noindex=True)


# --- Pages that need a login -------------------------------------------------------

@router.get("/account/my-page")
def my_page(request: Request, user=Depends(current_user), db: Session = Depends(get_db)):
    """The nav's "My Page": your teacher page, or the form to make one."""
    if user is None:
        return _login_first(request)
    own = teachers.get_by_user_id(db, user.id)
    return RedirectResponse(url=f"/teacher/{own.url_id}" if own else "/account/new-page", status_code=303)


@router.get("/account/password")
def update_password(request: Request, user=Depends(current_user)):
    return _guarded(request, "update_password", user)


@router.get("/account/new-page")
def create_page(request: Request, user=Depends(current_user)):
    return _guarded(request, "create", user, roles=("teacher", "admin"))


@router.get("/account/edit-page")
def edit_page(request: Request, user=Depends(current_user)):
    return _guarded(request, "edit_teacher", user, roles=("teacher", "admin"))


@router.get("/forum/new")
def new_post(request: Request, user=Depends(current_user)):
    return _guarded(request, "create_post", user)


@router.get("/validation")
def validation(request: Request, user=Depends(current_user)):
    return _guarded(request, "validation", user, roles=("teacher", "admin"))


@router.get("/admin")
def admin(request: Request, user=Depends(current_user)):
    return _guarded(request, "admin", user, roles=("admin",))


# --- Old /pages/*.html addresses -----------------------------------------------------

OLD_PAGES = {
    "homepage": "/", "index": "/donate", "about": "/about", "contact": "/contact", "partners": "/partners",
    "terms_conditions": "/terms", "wishlist_setup": "/wishlist-setup", "login": "/login", "register": "/register",
    "forgot": "/forgot-password", "reset_password": "/reset-password", "update_password": "/account/password",
    "create": "/account/new-page", "edit_teacher": "/account/edit-page", "validation": "/validation",
    "admin": "/admin", "forum": "/forum", "create_post": "/forum/new", "404": "/not-found", "403": "/",
}


def _old_page(target: str):
    def old_page(request: Request):
        query = request.url.query
        return RedirectResponse(url=target + (f"?{query}" if query else ""), status_code=301)
    return old_page


for _name, _target in OLD_PAGES.items():
    router.add_api_route(f"/pages/{_name}.html", _old_page(_target), methods=["GET"], include_in_schema=False)


# The SGO pages for helpstudents.net stay static files for now. Only these names are
# served, so nothing else in pages/ can be reached by a crafted path.
SGO_PAGES = {"home", "apply", "donate", "calculator", "success", "admin", "validation"}


@router.get("/pages/sgo_{name}.html", include_in_schema=False)
def sgo_page(name: str, request: Request, user=Depends(current_user)):
    if name not in SGO_PAGES:
        return render(request, "404", user, status_code=404)
    return FileResponse(f"pages/sgo_{name}.html", media_type="text/html")


@router.get("/pages/post.html", include_in_schema=False)
def old_post_page(id: int | None = None):
    return RedirectResponse(url=f"/forum/posts/{id}" if id else "/forum", status_code=301)


@router.get("/pages/teacher.html", include_in_schema=False)
def old_teacher_page(request: Request, db: Session = Depends(get_db)):
    """Old teacher links named no teacher: the page read it from the session. Use that once more.
    302, not 301: the answer depends on the session, so browsers must not remember it."""
    s = request.session
    teacher = teachers.get_by_location_and_name(db, s.get("state"), s.get("county"), s.get("district"),
                                                s.get("school"), s.get("teacher"))
    return RedirectResponse(url=f"/teacher/{teacher.url_id}" if teacher else "/donate", status_code=302)
