"""Request and response models of the SGO routes (see app/sgo_info.txt)."""
from pydantic import BaseModel


class SgoState(BaseModel):
    code: str
    name: str

class SgoBucket(BaseModel):
    state_code: str
    state_name: str
    is_active: bool
    available_balance: float
    total_raised: float
    total_spent: float

class SgoApplicationOut(BaseModel):
    """What the admin queue shows. Parent contact details stay on the server."""
    id: int
    status: str
    state_code: str
    student_name: str
    student_grade: str
    school_name: str
    shipping_street: str
    shipping_city: str
    shipping_zip: str
    household_size: int
    annual_income: float | None
    hardware_type: str
    hardware_cost: float | None
    verification_doc_url: str

class SgoStateCreate(BaseModel):
    code: str
    name: str
    is_active: bool = True

class SgoStateStatus(BaseModel):
    is_active: bool

class SgoFulfillmentRequest(BaseModel):
    state_code: str
    vendor_name: str
    vendor_order_number: str
    tracking_number: str
    hardware_cost: float
