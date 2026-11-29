"""Location lookup routes: state/county/district/school dropdown data and the teacher index.

get_* lists come from the schools directory (registration form);
index_* lists come from teachers who have a page (Donate page).
"""
from fastapi import APIRouter, Depends, Form, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.repositories import schools, teachers

router = APIRouter()


def _sorted_or_message(names: list[str], message: str):
    return sorted(names) if names else {"message": message}


#api gets a list of states from statecoutny table
@router.get("/api/get_states/")
def get_states(db: Session = Depends(get_db)):
    return sorted(schools.list_states(db))

#api gets the names of the counties in the desired state
@router.get("/api/get_counties/{state}")
def get_counties(state: str, db: Session = Depends(get_db)):
    return _sorted_or_message(schools.list_counties(db, state), f"No counties found for state: {state}")

#api gets the names of the school districts in the desired county and state
@router.get("/api/get_districts/{state}/{county}")
def get_districts(state: str, county: str, db: Session = Depends(get_db)):
    return _sorted_or_message(schools.list_districts(db, state, county),
                              f"No districts found for state: {state} and county: {county}")

#api gets the names of the school in the desired district, coutny, and state
@router.get("/api/get_schools/{state}/{county}/{district}")
def get_schools(state: str, county: str, district: str, db: Session = Depends(get_db)):
    return _sorted_or_message(schools.list_schools(db, state, county, district),
                              f"No schools found for state: {state}, county: {county}, and district: {district}")

#api gets a list of states from statecoutny table
@router.get("/api/index_states/")
def index_states(db: Session = Depends(get_db)):
    return sorted(teachers.index_states(db))

#api gets the names of the counties in the desired state
@router.get("/api/index_counties/{state}")
def index_counties(state: str, db: Session = Depends(get_db)):
    return _sorted_or_message(teachers.index_counties(db, state), f"No counties found for state: {state}")

#api gets the names of the school districts in the desired county and state
@router.get("/api/index_districts/{state}/{county}")
def index_districts(state: str, county: str, db: Session = Depends(get_db)):
    return _sorted_or_message(teachers.index_districts(db, state, county),
                              f"No districts found for state: {state} and county: {county}")

#api gets the names of the school in the desired district, coutny, and state
@router.get("/api/index_schools/{state}/{county}/{district}")
def index_schools(state: str, county: str, district: str, db: Session = Depends(get_db)):
    return _sorted_or_message(teachers.index_schools(db, state, county, district),
                              f"No schools found for state: {state}, county: {county}, and district: {district}")

###api gets the teachers and their url_id for the index
@router.post("/api/index_teachers/")
def index_teachers(state: str = Form(...),county: str = Form(None),district: str = Form(None),school: str = Form(None), db: Session = Depends(get_db)):
    matches = teachers.search(db, state, county, district, school)
    if not matches:
        raise HTTPException(status_code=404, detail="No teachers found with the given criteria.")
    return [{"name": teacher.name, "url_id": teacher.url_id} for teacher in matches]
