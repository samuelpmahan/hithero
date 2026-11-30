"""SGO (IRC Section 25F) tables: state buckets, student technology applications,
the uploaded proof of income, and the fulfillment ledger."""
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, LargeBinary, Numeric, String, func

from app.database import Base


class SgoState(Base):
    """One row per participating state: its 'bucket' of donated money."""
    __tablename__ = "sgo_states"

    code = Column(String(2), primary_key=True)
    name = Column(String(100), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    total_raised = Column(Numeric(12, 2), nullable=False, default=0)  # increased by donations (added with Stripe)
    total_spent = Column(Numeric(12, 2), nullable=False, default=0)   # increased by fulfillments
    # available balance = total_raised - total_spent


class SgoApplication(Base):
    __tablename__ = "sgo_applications"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    status = Column(String(20), nullable=False, default="pending")  # pending -> approved -> fulfilled, or pending -> rejected

    parent_name = Column(String(100), nullable=False)
    email = Column(String(254), nullable=False)
    phone_number = Column(String(25), nullable=False)

    student_name = Column(String(100), nullable=False)
    student_grade = Column(String(20), nullable=False)
    state_code = Column(String(2), ForeignKey("sgo_states.code"), nullable=False)
    county = Column(String(100), nullable=False)
    district = Column(String(150), nullable=False)
    school_name = Column(String(200), nullable=False)

    shipping_street = Column(String(150), nullable=False)
    shipping_city = Column(String(80), nullable=False)
    shipping_zip = Column(String(10), nullable=False)

    household_size = Column(Integer, nullable=False)
    annual_income = Column(Numeric(12, 2), nullable=False)
    hardware_type = Column(String(40), nullable=False)

    approved_at = Column(DateTime, nullable=True)
    approved_by = Column(Integer, nullable=True)       # registered_users.id of the admin
    fulfilled_at = Column(DateTime, nullable=True)
    hardware_cost = Column(Numeric(12, 2), nullable=True)


class SgoDocument(Base):
    """The proof-of-income file for an application (kept in its own table so list queries stay light)."""
    __tablename__ = "sgo_application_documents"

    id = Column(Integer, primary_key=True)
    application_id = Column(Integer, ForeignKey("sgo_applications.id"), nullable=False, unique=True)
    filename = Column(String(120), nullable=False)
    content_type = Column(String(50), nullable=False)
    data = Column(LargeBinary, nullable=False)


class SgoFulfillment(Base):
    """Append-only ledger: one row for every shipment paid out of a state bucket."""
    __tablename__ = "sgo_fulfillments"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    application_id = Column(Integer, ForeignKey("sgo_applications.id"), nullable=False)
    state_code = Column(String(2), ForeignKey("sgo_states.code"), nullable=False)
    vendor_name = Column(String(100), nullable=False)
    vendor_order_number = Column(String(100), nullable=False)
    tracking_number = Column(String(100), nullable=False)
    hardware_cost = Column(Numeric(12, 2), nullable=False)
    created_by = Column(Integer, nullable=True)        # registered_users.id of the admin

