"""Behaviour Justin added on main on Dec 3-6, kept in the new layers.

Each test is one change of his. They pass on main as of 14b7777 too (same
routes, same answers); here they make sure the rebuild didn't lose them.
"""
import datetime

from tests import helpers
from tests.helpers import fresh_db, no_rate_limits, outbox, requires_db  # noqa: F401  (fixtures)
from tests.seed import SEED_PASSWORD

pytestmark = requires_db


def logged_in(email):
    c = helpers.client(raise_errors=False)
    r = c.post("/api/v1/auth/login", json={"email": email, "password": SEED_PASSWORD})
    assert r.status_code == 200, r.text
    return c


def _db():
    from app.database import SessionLocal
    return SessionLocal()


# --- Admins add schools (/admin/add_school/) --------------------------------------

SCHOOL = {"state": "illinois", "county": " sangamon ", "district": "Springfield  District", "school_name": "New Elementary"}


def test_admin_adds_a_school_once(fresh_db):
    admin = logged_in("admin@example.com")
    r = admin.post("/admin/add_school/", data=SCHOOL)
    assert r.json() == {"message": "Added 'NEW ELEMENTARY' under 'SPRINGFIELD DISTRICT' (SANGAMON, Illinois)."}
    r = admin.post("/admin/add_school/", data=SCHOOL)
    assert r.status_code == 400
    assert r.json()["detail"].endswith("already exists.")
    assert "NEW ELEMENTARY" in helpers.client().get("/api/get_schools/Illinois/SANGAMON/SPRINGFIELD DISTRICT").json()


def test_only_admins_add_schools(fresh_db):
    assert logged_in("alice@example.com").post("/admin/add_school/", data=SCHOOL).status_code == 403
    assert helpers.client(raise_errors=False).post("/admin/add_school/", data=SCHOOL).status_code == 403


# --- Admins manage SGO states (/api/sgo/admin/states/) ---------------------------

def test_admin_adds_and_switches_sgo_states(fresh_db):
    admin = logged_in("admin@example.com")
    r = admin.post("/api/sgo/admin/states/", json={"code": "wa", "name": " Washington ", "is_active": False})
    assert r.json() == {"message": "Washington (WA) added to SGO states."}
    assert admin.post("/api/sgo/admin/states/", json={"code": "WA", "name": "Washington"}).status_code == 400
    assert admin.post("/api/sgo/admin/states/", json={"code": "WAS", "name": "x"}).status_code == 400
    assert "WA" not in [s["code"] for s in helpers.client().get("/api/sgo/get_approved_states/").json()]

    r = admin.patch("/api/sgo/admin/states/wa/status/", json={"is_active": True})
    assert r.json() == {"message": "WA status updated.", "is_active": True}
    assert "WA" in [s["code"] for s in helpers.client().get("/api/sgo/get_approved_states/").json()]
    assert admin.patch("/api/sgo/admin/states/ZZ/status/", json={"is_active": True}).status_code == 404


def test_only_admins_manage_sgo_states(fresh_db):
    alice = logged_in("alice@example.com")
    assert alice.post("/api/sgo/admin/states/", json={"code": "WA", "name": "Washington"}).status_code == 403
    assert alice.patch("/api/sgo/admin/states/IL/status/", json={"is_active": False}).status_code == 403


# --- Forum deletes take their children with them ---------------------------------

def test_deleting_a_comment_deletes_its_replies_and_fixes_the_count(fresh_db):
    """Post 1 has a comment with one reply (comment_count 2). Deleting the comment
    used to fail on the reply's foreign key."""
    admin = logged_in("admin@example.com")
    comments = helpers.client().get("/forum/comments/1/").json()
    top = next(c for c in comments if c["parent_comment_id"] is None)
    assert admin.delete(f"/forum/comment/{top['id']}/delete").status_code == 200
    assert helpers.client().get("/forum/comments/1/").json() == []
    assert helpers.client().get("/forum/get_post?post_id=1").json()["comment_count"] == 0


# --- A new reset link cancels the earlier ones ------------------------------------

def test_new_reset_request_cancels_earlier_links(fresh_db):
    from app.models import PasswordResetToken
    from app.repositories import users

    later = datetime.datetime.now(datetime.UTC).replace(tzinfo=None) + datetime.timedelta(hours=1)
    with _db() as db:
        users.add_reset_token(db, "bob@example.com", "first-token", later)
        db.commit()
        users.add_reset_token(db, "bob@example.com", "second-token", later)
        db.commit()
        now = later - datetime.timedelta(minutes=30)
        assert users.get_usable_reset_token(db, "first-token", now) is None
        assert users.get_usable_reset_token(db, "second-token", now) is not None
        db.query(PasswordResetToken).filter(PasswordResetToken.email == "bob@example.com").delete()
        db.commit()


# --- Rows sent to the browser never carry secrets ---------------------------------

def test_model_to_dict_leaves_out_passwords_and_images():
    from app.models import RegisteredUsers, TeacherList
    from app.utils import model_to_dict

    assert "password" not in model_to_dict(RegisteredUsers(email="a@b.c", password="hash"))
    assert "image_data" not in model_to_dict(TeacherList(name="A", image_data=b"png"))


# --- Profile reminders skip admins -------------------------------------------------

def test_profile_reminders_skip_admins(fresh_db):
    """The seeded admin has createCount 0 and no profile, but is not reminded."""
    from app.repositories import users

    with _db() as db:
        assert "admin@example.com" not in [u.email for u in users.without_profile(db)]
