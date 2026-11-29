"""Teacher routes: creating and editing profiles, the image upload, and public teacher pages.

Routes here only read the request and shape the answer. The rules live in
services/profiles.py and the queries in repositories/teachers.py.
"""
import base64

from fastapi import APIRouter, Depends, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser, get_current_email, get_current_id, get_index_cookie, require_member, require_role
from app.models import TeacherList
from app.repositories import teachers
from app.services import profiles
from app.services.teachers import fetch_random_teacher
from app.utils import teacher_url

router = APIRouter()


def _image_b64(teacher: TeacherList) -> str | None:
    return base64.b64encode(teacher.image_data).decode("utf-8") if teacher.image_data else None


def _remember_page(request: Request, teacher: TeacherList) -> None:
    """Keep the teacher being viewed in the session; teacher.html reads it back."""
    request.session["state"] = teacher.state
    request.session["county"] = teacher.county
    request.session["district"] = teacher.district
    request.session["school"] = teacher.school
    request.session["teacher"] = teacher.name


def _teacher_in_session(request: Request, db: Session) -> TeacherList | None:
    """The teacher whose page this session last opened."""
    return teachers.get_by_location_and_name(
        db,
        get_index_cookie("state", request),
        get_index_cookie("county", request),
        get_index_cookie("district", request),
        get_index_cookie("school", request),
        get_index_cookie("teacher", request),
    )


##this api allows a logged in user to create an item in the table teacher_list in the hithero database if they have not created a user already
@router.post("/profile/create_teacher_profile/")
def create_teacher_profile(request: Request, name: str = Form(...), state: str = Form(...), county: str = Form(...), district: str = Form(...), school: str = Form(...), aboutMe: str = Form(...), wishlist: str = Form(...), user: CurrentUser = Depends(require_member), db: Session = Depends(get_db)):
    created = profiles.create(db, user, get_current_email(request), name=name, state=state, county=county,
                              district=district, school=school, about_me=aboutMe, wishlist=wishlist)
    if not created:
        return {"message": "Unable to create new profile. Profile already created."}
    return {"message": "Teacher created successfully", "role": user.role}

##api gets a random teacher from the list teacher_list in the hithero data base
@router.get("/api/random_teacher/")
def get_random_teacher(request: Request, db: Session = Depends(get_db)):
    teacher = fetch_random_teacher(db)
    if not teacher:
        raise HTTPException(status_code=404, detail="No teachers found in the database")
    _remember_page(request, teacher)
    return {
        "name": teacher.name,
        "state": teacher.state,
        "county": teacher.county,
        "district": teacher.district,
        "school": teacher.school,
        "image_data": _image_b64(teacher),
    }

###api gets a teacher data from teacher_list table
@router.get("/api/get_teacher_info/")
def get_teacher_info(request: Request, db: Session = Depends(get_db)):
    teacher = _teacher_in_session(request, db)
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found")
    return {
        "state": teacher.state,
        "county": teacher.county,
        "district": teacher.district,
        "school": teacher.school,
        "name": teacher.name,
        "wishlist_url": teacher.wishlist_url,
        "about_me": teacher.about_me,
        "image_data": _image_b64(teacher),
    }

##api that updates about me info
@router.post("/profile/update_info/")
def update_info(request: Request, aboutMe: str = Form(...), user: CurrentUser = Depends(require_member), db: Session = Depends(get_db)):
    profiles.update(db, user.id, about_me=aboutMe)
    return {"message": "Info updated."}

##api that updates school
@router.post("/profile/update_teacher_school/")
def update_teacher_school(
    request: Request,
    state: str = Form(...),
    county: str = Form(...),
    district: str = Form(...),
    school: str = Form(...),
    user: CurrentUser = Depends(require_member), db: Session = Depends(get_db)
):
    profiles.update(db, user.id, state=state, county=county, district=district, school=school)
    return JSONResponse(content={"message": "School information updated successfully."})

##api that updates name
@router.post("/profile/update_teacher_name/")
def update_teacher_name(request: Request, teacher: str = Form(...), user: CurrentUser = Depends(require_member), db: Session = Depends(get_db)):
    profiles.update(db, user.id, name=teacher)
    return {"message": "Name updated."}

##api to update wishlist
@router.post("/profile/update_wishlist/")
def update_wishlist(request: Request, wishlist: str = Form(...), user: CurrentUser = Depends(require_member), db: Session = Depends(get_db)):
    profiles.set_wishlist(db, user.id, wishlist)
    return {"message": "Wishlist updated."}

#api that update the url of a teachers page
@router.post("/profile/update_url_id/")
def update_url_id(request: Request, url_id: str = Form(...), user: CurrentUser = Depends(require_member), db: Session = Depends(get_db)):
    profiles.set_url_id(db, user.id, url_id)
    return {"message": "URL ID updated successfully."}

###api used to update the logged in users teacher page image
@router.post("/profile/update_teacher_image/")
def edit_teacher_image(request: Request, image: UploadFile = Form(...), user: CurrentUser = Depends(require_member), db: Session = Depends(get_db)):
    profiles.check_image_size(image.size)
    profiles.set_image(db, user.id, image.file.read())
    return {"message": "Information updated."}

##api gets your page based on the id in reg_users and and regUserID in teacher_list
@router.get("/profile/myinfo/")
def get_myinfo(request: Request, id: int = Depends(get_current_id), db: Session = Depends(get_db)):
    teacher = teachers.get_by_user_id(db, id)
    if not teacher:
        return {"message": "Your account does not have a database listing"}
    _remember_page(request, teacher)
    return {"state": teacher.state, "county": teacher.county, "district": teacher.district,
            "school": teacher.school, "teacher": teacher.name}

#api to check if a user has edit acces to teacher page
@router.get("/api/check_access_teacher/")
def check_access_teacher(request: Request, user: CurrentUser = Depends(require_role("teacher")), db: Session = Depends(get_db)):
    teacher = _teacher_in_session(request, db)
    if teacher is not None and teacher.regUserID == user.id:
        return {"status": "success", "message": "Access granted"}
    raise HTTPException(status_code=403, detail="No access")

#api that gets today's Teacher of the Day (whoever has the most recent last_TOD)
@router.get("/api/teacher_of_the_day")
def get_teacher_of_the_day(request: Request, db: Session = Depends(get_db)):
    data = teachers.latest_teacher_of_the_day(db)
    if not data:
        raise HTTPException(status_code=404, detail="Teacher of the Day not found")
    request.session['state'] = data.state
    request.session['county'] = data.county
    if data.district:
        request.session['district'] = data.district
    if data.school:
        request.session['school'] = data.school
        request.session['teacher'] = data.name
    return {
        "state": data.state,
        "county": data.county,
        "district": data.district,
        "school": data.school,
        "name": data.name,
        "image_data": _image_b64(data),
        "url_id": data.url_id,
    }

###api to get a link for the url to your page to share
@router.get("/api/teacher_url/")
def get_teacher_url(request: Request, db: Session = Depends(get_db)):
    teacher = _teacher_in_session(request, db)
    if not teacher:
        raise HTTPException(status_code=404, detail="No matching teacher found")
    return {"url": teacher_url(teacher.url_id)}

##this api gets the token, gets the data, sets the data, then redirects
@router.get("/teacher/{url_id}")
def open_teacher_page(url_id: str, request: Request, db: Session = Depends(get_db)):
    teacher = teachers.get_by_url_id(db, url_id)
    if not teacher:
        return RedirectResponse(url="/pages/404.html")
    _remember_page(request, teacher)
    return RedirectResponse(url="/pages/teacher.html")
