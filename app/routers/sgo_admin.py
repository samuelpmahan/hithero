"""Admin SGO routes: bucket balances, the application queue, approvals, fulfillment, and proof download.

Every route needs an admin session (require_admin). The work is in services/sgo.py.
"""
from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import OLD_PATH, CurrentUser, require_admin
from app.schemas import Message
from app.sgo_schemas import SgoApplicationOut, SgoBucket, SgoFulfillmentRequest, SgoStateCreate, SgoStateStatus
from app.services import sgo

router = APIRouter()


def _fulfill(db: Session, caller: CurrentUser, application_id: int, body: SgoFulfillmentRequest) -> dict:
    sgo.fulfill(db, caller, application_id, sgo.Fulfillment(**body.model_dump()))
    return {"message": "Fulfillment recorded and cost deducted from the state bucket."}


def _document(db: Session, application_id: int) -> Response:
    doc = sgo.proof_of_income(db, application_id)
    return Response(
        content=bytes(doc.data),
        media_type=doc.content_type,
        headers={
            # Downloaded, never shown inside the site: an uploaded PDF can carry script,
            # and the sandbox policy stops it running with the site's origin if opened anyway.
            "Content-Disposition": f'attachment; filename="{doc.filename}"',
            "Content-Security-Policy": "sandbox",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


@router.get("/api/sgo/admin/states/", dependencies=[OLD_PATH])
def list_all_states(caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    """All configured SGO states, active and inactive."""
    return sgo.all_states(db)


@router.post("/api/sgo/admin/states/", dependencies=[OLD_PATH])
def create_sgo_state(body: SgoStateCreate, caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    added = sgo.add_state(db, body.code, body.name, body.is_active)
    return {"message": f"{added} added to SGO states."}


@router.patch("/api/sgo/admin/states/{state_code}/status/", dependencies=[OLD_PATH])
def update_state_status(state_code: str, body: SgoStateStatus,
                        caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    code = sgo.set_state_active(db, state_code, body.is_active)
    return {"message": f"{code} status updated.", "is_active": bool(body.is_active)}


@router.get("/api/sgo/admin/buckets/", dependencies=[OLD_PATH])
def get_buckets(caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    return sgo.buckets(db)


@router.get("/api/sgo/admin/applications/", dependencies=[OLD_PATH])
def list_applications(state: str = "ALL", status: str = sgo.STATUS_PENDING,
                      caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    return sgo.list_applications(db, state, status)


@router.post("/api/sgo/admin/applications/{application_id}/approve/", dependencies=[OLD_PATH])
def approve_application(application_id: int, caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    sgo.approve(db, caller, application_id)
    return {"message": "Application approved."}


@router.post("/api/sgo/admin/applications/{application_id}/reject/", dependencies=[OLD_PATH])
def reject_application(application_id: int, caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    """The admin page on main already calls this; see sgo.reject."""
    sgo.reject(db, caller, application_id)
    return {"message": "Application rejected."}


@router.post("/api/sgo/admin/applications/{application_id}/fulfill/", dependencies=[OLD_PATH])
def fulfill_application(application_id: int, body: SgoFulfillmentRequest,
                        caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    return _fulfill(db, caller, application_id, body)


@router.get("/api/sgo/admin/applications/{application_id}/document/", dependencies=[OLD_PATH])
def get_application_document(application_id: int, caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    return _document(db, application_id)


# --- /api/v1 (S-1) ---------------------------------------------------------------

@router.get("/api/v1/admin/sgo/buckets", response_model=list[SgoBucket])
def v1_buckets(caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    return sgo.buckets(db)


@router.get("/api/v1/admin/sgo/applications", response_model=list[SgoApplicationOut])
def v1_applications(state: str = "ALL", status: str = sgo.STATUS_PENDING,
                    caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    """Oldest first. state is a two-letter code or ALL; status is pending, approved or fulfilled."""
    return sgo.list_applications(db, state, status)


@router.post("/api/v1/admin/sgo/applications/{application_id}/approve", response_model=Message)
def v1_approve(application_id: int, caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    """404 if there is no such application, 409 if it isn't pending."""
    sgo.approve(db, caller, application_id)
    return {"message": "Application approved."}


@router.post("/api/v1/admin/sgo/applications/{application_id}/reject", response_model=Message)
def v1_reject(application_id: int, caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    """404 if there is no such application, 409 if it isn't pending."""
    sgo.reject(db, caller, application_id)
    return {"message": "Application rejected."}


@router.post("/api/v1/admin/sgo/applications/{application_id}/fulfillment", response_model=Message)
def v1_fulfill(application_id: int, body: SgoFulfillmentRequest,
               caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    """Records the shipment and pays for it from the state's bucket. 409 if the
    application isn't approved; 400 if the bucket can't cover it."""
    return _fulfill(db, caller, application_id, body)


@router.get("/api/v1/admin/sgo/applications/{application_id}/document")
def v1_document(application_id: int, caller: CurrentUser = Depends(require_admin), db: Session = Depends(get_db)):
    """The proof-of-income file, shown inline."""
    return _document(db, application_id)
