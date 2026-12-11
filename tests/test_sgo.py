"""SGO (IRC Section 25F): applying, approving, rejecting and fulfilling, end to end
on a freshly seeded database. Reads are in the sgo_* and v1_sgo_* golden files.

Seed: Illinois has $1,000 and Texas $0; Idaho is inactive. Application 1
(Sam Student) is pending and 2 (Ada Approved) is approved, both in Illinois.
"""
from tests import helpers
from tests.helpers import fresh_db, no_rate_limits, outbox, requires_db  # noqa: F401  (fixtures)
from tests.seed import SEED_PASSWORD
from tests.test_flows import TINY_PNG

pytestmark = requires_db
V1 = "/api/v1"
PDF = b"%PDF-1.4 test proof"

FORM = {
    "parent_name": "Robin O'Neil", "email": "Robin@Example.com", "phone_number": "555 123 4567",
    "student_name": "Kim O'Neil", "student_grade": "7",
    # The school directory says "Illinois"; the bucket is "IL". Either must find the school.
    "state": "il", "county": "Sangamon", "district": "Springfield District", "school": "Douglas Middle",
    "shipping_street": "12 Elm St", "shipping_city": "Springfield", "shipping_zip": "62704",
    "household_size": "3", "annual_income": "52000.499", "hardware_type": "Windows Laptop",
    "recaptcha_response": "ok",
}


def logged_in(email):
    c = helpers.client()
    assert c.post(f"{V1}/auth/login", json={"email": email, "password": SEED_PASSWORD}).status_code == 200
    return c


def apply(c, path=f"{V1}/sgo/applications", proof=PDF, **changes):
    return c.post(path, data={**FORM, **changes}, files={"verification_doc": ("../../my proof!.pdf", proof)})


def queue(admin, status, state="ALL"):
    return {a["student_name"]: a for a in admin.get(f"{V1}/admin/sgo/applications?status={status}&state={state}").json()}


def test_apply_then_approve_and_fulfill(fresh_db):
    public = helpers.client()
    r = apply(public)
    assert r.status_code == 201, r.text
    assert r.json()["message"].startswith("Application submitted successfully!")
    # Same parent and student while the first is open: refused.
    assert apply(public, student_name="kim o’neil").json() == {"detail": "An application for this student is already on file."}

    admin = logged_in("admin@example.com")
    kim = queue(admin, "pending")["Kim O’Neil"]  # apostrophes become typographic ones
    assert (kim["annual_income"], kim["hardware_type"], kim["state_code"]) == (52000.5, "Windows Laptop", "IL")
    doc = admin.get(kim["verification_doc_url"])
    assert (doc.content, doc.headers["content-type"]) == (PDF, "application/pdf")
    assert doc.headers["content-disposition"] == 'attachment; filename="my proof.pdf"'
    assert doc.headers["content-security-policy"] == "sandbox"
    assert doc.headers["cache-control"] == "no-store"

    assert admin.post(f"{V1}/admin/sgo/applications/{kim['id']}/approve").json() == {"message": "Application approved."}
    assert admin.post(f"{V1}/admin/sgo/applications/{kim['id']}/approve").status_code == 409
    assert admin.post(f"{V1}/admin/sgo/applications/999/approve").status_code == 404

    order = {"state_code": "IL", "vendor_name": "Dell", "vendor_order_number": "PO-1",
             "tracking_number": "1Z999", "hardware_cost": 400.004}
    path = f"{V1}/admin/sgo/applications/{kim['id']}/fulfillment"
    assert admin.post(path, json={**order, "state_code": "TX"}).json() == {
        "detail": "The state bucket does not match this application."}
    assert admin.post(path, json={**order, "hardware_cost": 0}).status_code == 400
    assert admin.post(path, json={**order, "vendor_name": "<script>"}).status_code == 400
    assert admin.post(path, json=order).json() == {"message": "Fulfillment recorded and cost deducted from the state bucket."}
    assert admin.post(path, json=order).status_code == 409  # already shipped

    il = {b["state_code"]: b for b in admin.get(f"{V1}/admin/sgo/buckets").json()}["IL"]
    assert (il["total_spent"], il["available_balance"]) == (400.0, 600.0)
    assert queue(admin, "fulfilled")["Kim O’Neil"]["hardware_cost"] == 400.0


def test_fulfill_needs_enough_in_the_bucket(fresh_db):
    admin = logged_in("admin@example.com")
    ada = queue(admin, "approved", "IL")["Ada Approved"]
    order = {"state_code": "IL", "vendor_name": "Dell", "vendor_order_number": "PO-2",
             "tracking_number": "1Z1", "hardware_cost": 1000.01}
    r = admin.post(f"{V1}/admin/sgo/applications/{ada['id']}/fulfillment", json=order)
    assert r.json() == {"detail": "The IL bucket does not have enough available balance to cover this order."}
    # Nothing moved: still approved, nothing spent.
    assert "Ada Approved" in queue(admin, "approved")
    assert admin.get(f"{V1}/admin/sgo/buckets").json()[0]["total_spent"] == 0.0


def test_reject_lets_the_family_apply_again(fresh_db):
    admin = logged_in("admin@example.com")
    sam = queue(admin, "pending")["Sam Student"]
    assert logged_in("alice@example.com").post(f"{V1}/admin/sgo/applications/{sam['id']}/reject").status_code == 403
    assert admin.post(f"{V1}/admin/sgo/applications/{sam['id']}/reject").json() == {"message": "Application rejected."}
    assert admin.post(f"{V1}/admin/sgo/applications/{sam['id']}/reject").status_code == 409
    assert "Sam Student" in queue(admin, "rejected")
    r = apply(helpers.client(), email="parent@example.com", student_name="Sam Student",
              county="Sangamon", school="Lincoln Elementary")
    assert r.status_code == 201, r.text


def test_apply_refuses_bad_input(fresh_db):
    c = helpers.client()
    cases = [
        ({"state": "ID"}, PDF, "That state is not currently participating in the SGO program."),
        ({"school": "Nowhere High"}, PDF, "Please choose your school from the list."),
        ({"student_grade": "13"}, PDF, "Please choose a valid grade."),
        ({"household_size": "7"}, PDF, "Please choose a valid household size."),
        ({"shipping_zip": "6270"}, PDF, "Please enter a valid 5-digit ZIP code."),
        ({}, b"just text", "Proof of income must be a PDF, PNG, or JPG file."),
        ({}, b"", "Please attach your proof of income."),
        ({}, b"%PDF-" + b"0" * (5 * 1024 * 1024), "The proof of income file is too large (5 MB maximum)."),
    ]
    for changes, proof, detail in cases:
        r = apply(c, proof=proof, **changes)
        assert (r.status_code, r.json()) == (400, {"detail": detail}), changes
    assert apply(c, proof=TINY_PNG).status_code == 201  # a PNG is fine


def test_old_paths_still_work(fresh_db):
    """The old /api/sgo/ routes call the same services (pages on main still use them)."""
    r = apply(helpers.client(), path="/api/sgo/apply/")
    assert r.status_code == 200, r.text
    admin = logged_in("admin@example.com")
    sam = queue(admin, "pending")["Sam Student"]
    assert admin.post(f"/api/sgo/admin/applications/{sam['id']}/approve/").json() == {"message": "Application approved."}
    r = admin.post(f"/api/sgo/admin/applications/{sam['id']}/fulfill/", json={
        "state_code": "IL", "vendor_name": "HP", "vendor_order_number": "9", "tracking_number": "T", "hardware_cost": 10})
    assert r.status_code == 200, r.text
    kim = queue(admin, "pending")["Kim O’Neil"]
    assert admin.post(f"/api/sgo/admin/applications/{kim['id']}/reject/").status_code == 200
    assert helpers.client().post(f"/api/sgo/admin/applications/{kim['id']}/reject/").status_code == 403
