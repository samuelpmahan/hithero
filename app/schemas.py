"""Pydantic models for request and response data."""
import datetime
from pydantic import BaseModel, Field

class CreatePostRequest(BaseModel):
    """Defines the expected input structure for creating a new forum post."""
    title: str
    content: str

class PostDisplay(BaseModel):
    """Schema for returning post data."""
    id: int
    title: str
    content: str
    user_id: int
    created_at: datetime.datetime
    upvote_count: int
    comment_count: int

    class Config:
        from_attributes = True

class VoteInput(BaseModel):
    """Defines the expected input structure for posting a vote."""
    vote_type: int = Field(..., description="1 for Upvote, -1 for Downvote")

class PostUpdate(BaseModel):
    """Schema for the data received when updating a post."""
    title: str
    content: str

# --- /api/v1 request and response shapes (S-1) ------------------------------
# Requests are JSON bodies. Responses list exactly the fields the pages get;
# anything else on the database row stays on the server.

class Login(BaseModel):
    email: str
    password: str

class Registration(BaseModel):
    name: str
    email: str
    phone_number: str
    password: str
    confirm_password: str
    state: str
    county: str
    district: str
    school: str
    recaptcha_response: str

class PasswordResetRequest(BaseModel):
    email: str

class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str
    confirm_password: str

class PasswordChange(BaseModel):
    old_password: str
    new_password: str
    new_password_confirmed: str

class Message(BaseModel):
    message: str

class LoginResult(BaseModel):
    message: str
    role: str
    createCount: int | None

class Me(BaseModel):
    user_id: int
    role: str
    email: str

class TeacherCard(BaseModel):
    """A teacher in a list or on the homepage. The photo is fetched from image_url."""
    url_id: str
    name: str | None
    state: str | None
    county: str | None
    district: str | None
    school: str | None
    image_url: str | None

class Teacher(TeacherCard):
    """One teacher's page."""
    about_me: str | None
    wishlist_url: str | None
    share_url: str
    can_edit: bool

class NewTeacherProfile(BaseModel):
    name: str
    state: str
    county: str
    district: str
    school: str
    about_me: str
    wishlist: str = Field(..., description="Amazon wishlist link; the site's associate tag is added")

class TeacherProfileChanges(BaseModel):
    """Only the fields that are sent change."""
    name: str | None = None
    about_me: str | None = None
    wishlist: str | None = Field(None, description="Amazon wishlist link; the site's associate tag is added")
    url_id: str | None = None
    state: str | None = None
    county: str | None = None
    district: str | None = None
    school: str | None = None

class PendingTeacher(BaseModel):
    id: int
    name: str | None
    email: str | None
    state: str | None
    county: str | None
    district: str | None
    school: str | None
    phone_number: str | None
    report: int | None
    emailed: int | None

class CommentIn(BaseModel):
    content: str
    parent_comment_id: int | None = None

class CommentEdit(BaseModel):
    content: str

class CommentOut(BaseModel):
    id: int
    post_id: int
    user_id: int
    content: str
    parent_comment_id: int | None
    created_at: datetime.datetime

    class Config:
        from_attributes = True

class TeacherReportRequest(BaseModel):
    state: str
    county: str | None = None
    district: str | None = None
    school: str | None = None

class NewAdmin(BaseModel):
    email: str
    password: str
    confirm_password: str
    admin_secret: str

class ContactMessage(BaseModel):
    name: str
    email: str
    subject: str
    message: str
    recaptcha_response: str

class PartnerPromo(BaseModel):
    slug: str
    image_url: str
    title: str


class ValidationAuditEntry(BaseModel):
    """One row of the validation audit log (admin page)."""
    created_at: datetime.datetime
    action: str
    actor_email: str | None
    actor_role: str | None
    subject_email: str | None
    subject_name: str | None
    state: str | None
    county: str | None
    district: str | None
    school: str | None

    class Config:
        from_attributes = True

# --- SGO ---------------------------------------------------------------------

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
