"""S-1: the /api/v1 write paths, end to end on a freshly seeded database.

Reads are covered by the v1_* golden files in tests/golden/responses.json.
"""
import logging
import re

from tests import helpers
from tests.helpers import fresh_db, no_rate_limits, outbox, requires_db  # noqa: F401  (fixtures)
from tests.seed import SEED_PASSWORD
from tests.test_flows import TINY_PNG

pytestmark = requires_db
V1 = "/api/v1"


def logged_in(email):
    c = helpers.client()
    r = c.post(f"{V1}/auth/login", json={"email": email, "password": SEED_PASSWORD})
    assert r.status_code == 200, r.text
    return c


def test_login_me_logout(fresh_db):
    c = helpers.client()
    r = c.post(f"{V1}/auth/login", json={"email": "alice@example.com", "password": "wrong"})
    assert r.status_code == 401
    r = c.post(f"{V1}/auth/login", json={"email": "alice@example.com", "password": SEED_PASSWORD})
    assert r.json() == {"message": "Login successful as teacher", "role": "teacher", "createCount": 1}
    assert c.get(f"{V1}/me").json() == {"user_id": 2, "role": "teacher", "email": "alice@example.com"}
    assert c.post(f"{V1}/auth/logout").status_code == 204
    assert c.get(f"{V1}/me").status_code == 401


def test_register_then_approve_by_id(fresh_db):
    outbox = fresh_db
    r = helpers.client().post(f"{V1}/auth/register", json={
        "name": "Dana Diaz", "email": "dana@example.com", "phone_number": "5551112222",
        "password": "Passw0rd!", "confirm_password": "Passw0rd!", "state": "Illinois", "county": "Sangamon",
        "district": "Springfield District", "school": "Lincoln Elementary", "recaptcha_response": "ok"})
    assert r.json()["message"].startswith("User registered successfully")

    alice = logged_in("alice@example.com")
    pending = {p["email"]: p["id"] for p in alice.get(f"{V1}/pending-teachers").json()}
    assert set(pending) == {"pending@example.com", "dana@example.com"}

    carol = logged_in("carol@example.com")  # another district
    assert carol.post(f"{V1}/pending-teachers/{pending['dana@example.com']}/approve").status_code == 403
    assert carol.post(f"{V1}/pending-teachers/{pending['dana@example.com']}/report").status_code == 403
    assert carol.get(f"{V1}/pending-teachers").json() == []

    assert alice.post(f"{V1}/pending-teachers/{pending['dana@example.com']}/mark-emailed").status_code == 200
    r = alice.post(f"{V1}/pending-teachers/{pending['dana@example.com']}/approve")
    assert r.json() == {"message": "User validated."}
    assert outbox.sent[-1]["recipients"]["to"][0]["address"] == "dana@example.com"
    assert alice.post(f"{V1}/pending-teachers/{pending['dana@example.com']}/approve").status_code == 404

    assert alice.delete(f"{V1}/pending-teachers/{pending['pending@example.com']}").status_code == 403
    admin = logged_in("admin@example.com")
    assert admin.delete(f"{V1}/pending-teachers/{pending['pending@example.com']}").status_code == 204
    assert admin.get(f"{V1}/pending-teachers").json() == []

    # Every action is in the validation log, newest first; refused ones aren't.
    log = admin.get(f"{V1}/admin/validation-log").json()
    assert [(e["action"], e["actor_email"], e["actor_role"], e["subject_email"]) for e in log] == [
        ("delete", "admin@example.com", "admin", "pending@example.com"),
        ("approve", "alice@example.com", "teacher", "dana@example.com"),
        ("mark-emailed", "alice@example.com", "teacher", "dana@example.com"),
    ]
    assert log[1]["district"] == "Springfield District"
    assert log[1]["subject_name"] == "Dana Diaz"
    teacher_actions = admin.get(f"{V1}/admin/validation-log?teachers_only=true").json()
    assert {e["actor_role"] for e in teacher_actions} == {"teacher"}
    assert len(teacher_actions) == 2
    assert alice.get(f"{V1}/admin/validation-log").status_code == 403


def test_password_reset_and_change(fresh_db):
    outbox = fresh_db
    c = helpers.client()
    c.post(f"{V1}/auth/password-reset", json={"email": "bob@example.com"})
    token = re.search(r"token=([\w-]+)", outbox.sent[-1]["content"]["plainText"]).group(1)
    r = c.post(f"{V1}/auth/password-reset/confirm",
               json={"token": token, "new_password": "New-Passw0rd!", "confirm_password": "New-Passw0rd!"})
    assert r.status_code == 200

    bob = helpers.client()
    bob.post(f"{V1}/auth/login", json={"email": "bob@example.com", "password": "New-Passw0rd!"})
    r = bob.put(f"{V1}/me/password", json={"old_password": "wrong", "new_password": "x", "new_password_confirmed": "x"})
    assert r.status_code == 400
    r = bob.put(f"{V1}/me/password", json={
        "old_password": "New-Passw0rd!", "new_password": SEED_PASSWORD, "new_password_confirmed": SEED_PASSWORD})
    assert r.json() == {"message": "Password updated successfully"}
    logged_in("bob@example.com")


def test_teacher_profile_create_change_and_photo(fresh_db):
    admin = logged_in("admin@example.com")  # admins may create pages
    r = admin.post(f"{V1}/me/teacher-profile", json={
        "name": "Ada Admin", "state": "Illinois", "county": "Sangamon", "district": "Springfield District",
        "school": "Lincoln Elementary", "about_me": "Hi", "wishlist": "https://www.amazon.com/hz/wishlist/ls/ADA"})
    assert r.status_code == 201
    page = r.json()
    assert page["can_edit"]
    assert page["wishlist_url"].endswith("tag=h0mer00mher0-20")

    alice = logged_in("alice@example.com")
    r = alice.post(f"{V1}/me/teacher-profile", json={
        "name": "x", "state": "x", "county": "x", "district": "x", "school": "x", "about_me": "x", "wishlist": "x"})
    assert r.status_code == 409

    r = alice.patch(f"{V1}/me/teacher-profile", json={"about_me": "New bio", "url_id": "alice-adams"})
    assert r.json()["about_me"] == "New bio"
    assert r.json()["url_id"] == "alice-adams"
    assert r.json()["name"] == "Alice Adams"  # untouched
    assert alice.patch(f"{V1}/me/teacher-profile", json={"url_id": "bob5678"}).status_code == 409
    assert alice.patch(f"{V1}/me/teacher-profile", json={"url_id": "no spaces"}).status_code == 400

    r = alice.put(f"{V1}/me/teacher-profile/image", files={"image": ("me.png", TINY_PNG, "image/png")})
    assert r.status_code == 200
    page = helpers.client().get(f"{V1}/teachers/alice-adams").json()
    assert page["image_url"] == "/api/v1/teachers/alice-adams/image"

    visitor = helpers.client()
    r = visitor.get(page["image_url"])
    assert r.content == TINY_PNG
    assert r.headers["content-type"] == "image/png"
    assert r.headers["cache-control"] == "public, max-age=3600"
    again = visitor.get(page["image_url"], headers={"If-None-Match": r.headers["etag"]})
    assert again.status_code == 304
    assert again.content == b""

    r = alice.put(f"{V1}/me/teacher-profile/image", files={"image": ("me.png", b"not an image", "image/png")})
    assert r.status_code == 400


def test_forum(fresh_db):
    alice, bob, admin = logged_in("alice@example.com"), logged_in("bob@example.com"), logged_in("admin@example.com")
    assert helpers.client().post(f"{V1}/forum/posts", json={"title": "t", "content": "c"}).status_code == 401
    r = alice.post(f"{V1}/forum/posts", json={"title": "<b>Hi</b><script>x</script>", "content": "Body"})
    assert r.status_code == 201
    post = r.json()
    assert post["title"] == "<b>Hi</b>x"

    assert bob.patch(f"{V1}/forum/posts/{post['id']}", json={"title": "Mine", "content": "now"}).status_code == 403
    assert alice.patch(f"{V1}/forum/posts/{post['id']}", json={"title": "Edited", "content": "now"}).json()["title"] == "Edited"

    assert bob.put(f"{V1}/forum/posts/{post['id']}/vote", json={"vote_type": 1}).json()["upvote_count"] == 1
    assert bob.put(f"{V1}/forum/posts/{post['id']}/vote", json={"vote_type": 1}).json()["upvote_count"] == 0
    assert bob.put(f"{V1}/forum/posts/{post['id']}/vote", json={"vote_type": 5}).status_code == 400

    r = bob.post(f"{V1}/forum/posts/{post['id']}/comments", json={"content": "Nice"})
    assert r.status_code == 201
    comment = r.json()
    assert alice.patch(f"{V1}/forum/comments/{comment['id']}", json={"content": "x"}).status_code == 403
    assert bob.patch(f"{V1}/forum/comments/{comment['id']}", json={"content": "Nicer"}).json()["content"] == "Nicer"
    assert [c["content"] for c in helpers.client().get(f"{V1}/forum/posts/{post['id']}/comments").json()] == ["Nicer"]

    assert bob.delete(f"{V1}/forum/comments/{comment['id']}").status_code == 403
    assert admin.delete(f"{V1}/forum/comments/{comment['id']}").status_code == 204
    assert admin.delete(f"{V1}/forum/posts/{post['id']}").status_code == 204
    assert helpers.client().get(f"{V1}/forum/posts/{post['id']}").status_code == 404


def test_admin_accounts(fresh_db):
    admin = logged_in("admin@example.com")
    body = {"email": "new.admin@example.com", "password": "Long-enough1", "confirm_password": "Long-enough1"}
    assert admin.post(f"{V1}/admin/admins", json={**body, "admin_secret": "wrong"}).status_code == 403
    assert admin.post(f"{V1}/admin/admins", json={**body, "admin_secret": "test-admin-secret"}).status_code == 201
    logged_in_new = helpers.client()
    r = logged_in_new.post(f"{V1}/auth/login", json={"email": "new.admin@example.com", "password": "Long-enough1"})
    assert r.json()["role"] == "admin"

    secret = {"X-Admin-Secret": "test-admin-secret"}
    assert admin.delete(f"{V1}/admin/users/carol@example.com", headers={"X-Admin-Secret": "wrong"}).status_code == 403
    # Carol has a post, a comment and a vote. They used to make deletion fail
    # (500, then 409); now her post and comment stay, credited to a placeholder.
    posts_before = {p["id"]: p for p in helpers.client().get(f"{V1}/forum/posts").json()}
    assert admin.delete(f"{V1}/admin/users/carol@example.com", headers=secret).status_code == 200
    assert helpers.client().post(f"{V1}/auth/login", json={"email": "carol@example.com",
                                                            "password": SEED_PASSWORD}).status_code == 401
    posts_after = {p["id"]: p for p in helpers.client().get(f"{V1}/forum/posts").json()}
    assert posts_after.keys() == posts_before.keys()
    carol_id = next(p["user_id"] for p in posts_before.values() if p["title"] == "Fundraising tips")
    placeholder = posts_after[next(i for i, p in posts_before.items() if p["user_id"] == carol_id)]["user_id"]
    assert placeholder != carol_id
    assert carol_id not in {p["user_id"] for p in posts_after.values()}
    assert all(posts_after[i]["upvote_count"] == posts_before[i]["upvote_count"] for i in posts_before)
    comments = [c for p in posts_after for c in helpers.client().get(f"{V1}/forum/posts/{p}/comments").json()]
    assert carol_id not in {c["user_id"] for c in comments}
    # The placeholder can't be deleted or logged into.
    assert admin.delete(f"{V1}/admin/users/deleted-user@helpteachers.invalid", headers=secret).status_code == 404
    # The new admin comments and votes, then is deleted: the comment moves to
    # the same placeholder, and the vote total stays.
    logged_in_new.post(f"{V1}/forum/posts/1/comments", json={"content": "Bye!"})
    upvotes = logged_in_new.put(f"{V1}/forum/posts/1/vote", json={"vote_type": 1}).json()["upvote_count"]
    assert admin.delete(f"{V1}/admin/users/new.admin@example.com", headers=secret).status_code == 200
    bye = [c for c in helpers.client().get(f"{V1}/forum/posts/1/comments").json() if c["content"] == "Bye!"]
    assert [c["user_id"] for c in bye] == [placeholder]
    assert helpers.client().get(f"{V1}/forum/posts/1").json()["upvote_count"] == upvotes
    assert admin.delete(f"{V1}/admin/users/new.admin@example.com", headers=secret).status_code == 404
    assert logged_in("alice@example.com").delete(
        f"{V1}/admin/users/bob@example.com", headers={"X-Admin-Secret": "test-admin-secret"}).status_code == 403

    r = admin.post(f"{V1}/admin/reports/teacher-list", json={"state": "Illinois"})
    assert r.status_code == 200
    assert r.content.startswith(b"%PDF")


def test_contact(outbox):
    r = helpers.client().post(f"{V1}/contact", json={
        "name": "Jo", "email": "jo@example.com", "subject": "Hi", "message": "<i>Hello</i>", "recaptcha_response": "ok"})
    assert r.json() == {"message": "Email sent successfully!"}
    assert "<i>" not in outbox.sent[-1]["content"]["html"]


def test_old_paths_are_logged(caplog):
    caplog.set_level(logging.INFO, logger="app.old_api")
    c = helpers.client()
    c.get("/api/get_states/")
    c.get("/api/get_counties/Illinois")
    c.get(f"{V1}/locations/states")
    assert [r.getMessage() for r in caplog.records] == [
        "Old API path used: GET /api/get_states/",
        "Old API path used: GET /api/get_counties/{state}",
    ]



def test_old_partner_slugs_open_the_homepage_banner():
    r = helpers.client().get("/seattlewolf")
    assert r.status_code == 307
    assert r.headers["location"] == "/?partner=seattlewolf"
    assert helpers.client().get("/robots.txt").text.startswith("User-agent: *")
