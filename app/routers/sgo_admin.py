"""Admin SGO routes: bucket balances, the application queue, approvals, fulfillment, and proof download.

Every route in this file requires an admin session (enforced on the server, not just on the page).
"""
import logging
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import func, select, update

from app.database import SessionLocal
from app.dependencies import get_current_id, get_current_role
from app.services import sgo as rules
from app.sgo_models import SgoApplication, SgoDocument, SgoFulfillment, SgoState

logger = logging.getLogger(__name__)


def require_admin(role=Depends(get_current_role)):
    if role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")


router = APIRouter(dependencies=[Depends(require_admin)])


class FulfillmentRequest(BaseModel):
    state_code: str
    vendor_name: str
    vendor_order_number: str
    tracking_number: str
    hardware_cost: float


def _money(value):
    return None if value is None else float(value)


@router.get("/api/sgo/admin/buckets/")
def get_buckets():
    db = SessionLocal()
    try:
        states = db.execute(
            select(SgoState).where(SgoState.is_active == True).order_by(SgoState.name)  # noqa: E712
        ).scalars().all()
        return [
            {
                "state_code": s.code,
                "state_name": s.name,
                "available_balance": float(s.total_raised - s.total_spent),
                "total_raised": float(s.total_raised),
                "total_spent": float(s.total_spent),
            }
            for s in states
        ]
    finally:
        db.close()


@router.get("/api/sgo/admin/applications/")
def list_applications(state: str = "ALL", status: str = rules.STATUS_PENDING):
    status = status.strip().lower()
    if status not in rules.STATUSES:
        raise HTTPException(status_code=400, detail="Unknown status filter.")
    db = SessionLocal()
    try:
        query = select(SgoApplication).where(SgoApplication.status == status)
        if state.strip().upper() != "ALL":
            query = query.where(SgoApplication.state_code == state.strip().upper())
        applications = db.execute(
            query.order_by(SgoApplication.created_at, SgoApplication.id)
        ).scalars().all()
        return [
            {
                "id": a.id,
                "status": a.status,
                "state_code": a.state_code,
                "student_name": a.student_name,
                "student_grade": a.student_grade,
                "school_name": a.school_name,
                "shipping_street": a.shipping_street,
                "shipping_city": a.shipping_city,
                "shipping_zip": a.shipping_zip,
                "household_size": a.household_size,
                "annual_income": _money(a.annual_income),
                "hardware_type": a.hardware_type,
                "hardware_cost": _money(a.hardware_cost),
                "verification_doc_url": f"/api/sgo/admin/applications/{a.id}/document/",
            }
            for a in applications
        ]
    finally:
        db.close()


@router.post("/api/sgo/admin/applications/{application_id}/approve/")
def approve_application(application_id: int, admin_id=Depends(get_current_id)):
    db = SessionLocal()
    try:
        # Only a pending application can be approved; the WHERE clause makes this safe against double-clicks.
        result = db.execute(
            update(SgoApplication)
            .where((SgoApplication.id == application_id) & (SgoApplication.status == rules.STATUS_PENDING))
            .values(status=rules.STATUS_APPROVED, approved_at=func.now(), approved_by=admin_id)
        )
        if result.rowcount == 0:
            db.rollback()
            exists = db.execute(select(SgoApplication.id).where(SgoApplication.id == application_id)).first()
            if not exists:
                raise HTTPException(status_code=404, detail="Application not found.")
            raise HTTPException(status_code=409, detail="Only pending applications can be approved.")
        db.commit()
        return {"message": "Application approved."}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"SGO approve error: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal Server Error")
    finally:
        db.close()


@router.post("/api/sgo/admin/applications/{application_id}/fulfill/")
def fulfill_application(application_id: int, body: FulfillmentRequest, admin_id=Depends(get_current_id)):
    # NOTE: every failure here is 400/409 (never 404/403) because the admin page parses the JSON "detail".
    try:
        state_code = body.state_code.strip().upper()
        vendor = rules.clean_reference(body.vendor_name, "Vendor name")
        order_number = rules.clean_reference(body.vendor_order_number, "Vendor order number")
        tracking = rules.clean_reference(body.tracking_number, "Tracking number")
        cost = rules.to_money(body.hardware_cost, "Hardware cost", rules.MAX_HARDWARE_COST, minimum=Decimal("0.01"))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    db = SessionLocal()
    try:
        application = db.execute(
            select(SgoApplication.id, SgoApplication.state_code).where(SgoApplication.id == application_id)
        ).first()
        if not application:
            raise HTTPException(status_code=400, detail="Application not found.")
        if application.state_code != state_code:
            raise HTTPException(status_code=400, detail="The state bucket does not match this application.")

        # Step 1: claim the application. Only one request can move it from approved to fulfilled.
        claimed = db.execute(
            update(SgoApplication)
            .where((SgoApplication.id == application_id) & (SgoApplication.status == rules.STATUS_APPROVED))
            .values(status=rules.STATUS_FULFILLED, fulfilled_at=func.now(), hardware_cost=cost)
        )
        if claimed.rowcount == 0:
            raise HTTPException(status_code=409, detail="Only approved applications can be fulfilled.")

        # Step 2: take the money out of the bucket, but only if the balance covers it.
        spent = db.execute(
            update(SgoState)
            .where((SgoState.code == state_code) & ((SgoState.total_raised - SgoState.total_spent) >= cost))
            .values(total_spent=SgoState.total_spent + cost)
        )
        if spent.rowcount == 0:
            raise HTTPException(
                status_code=400,
                detail=f"The {state_code} bucket does not have enough available balance to cover this order.",
            )

        # Step 3: record it in the ledger. Everything above is one transaction: all of it, or none of it.
        db.add(SgoFulfillment(
            application_id=application_id, state_code=state_code, vendor_name=vendor,
            vendor_order_number=order_number, tracking_number=tracking,
            hardware_cost=cost, created_by=admin_id,
        ))
        db.commit()
        return {"message": "Fulfillment recorded and cost deducted from the state bucket."}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"SGO fulfillment error: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal Server Error")
    finally:
        db.close()


@router.get("/api/sgo/admin/applications/{application_id}/document/")
def get_application_document(application_id: int):
    db = SessionLocal()
    try:
        doc = db.execute(
            select(SgoDocument).where(SgoDocument.application_id == application_id)
        ).scalar_one_or_none()
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found.")
        return Response(
            content=bytes(doc.data),
            media_type=doc.content_type,
            headers={
                "Content-Disposition": f'inline; filename="{doc.filename}"',
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "no-store",
            },
        )
    finally:
        db.close()