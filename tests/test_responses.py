"""BE1-4: saved responses for every GET route, against the seeded database.

Each case calls one GET route as a given user (logged out, teacher or
admin) and compares status, redirect target, body and the session the
response leaves behind with that case's entry in tests/golden/responses.json.
Moving code between layers must not change what the pages receive.

Large static bodies (HTML pages, ads.txt, sitemap.xml) are stored as a
SHA-256 so the golden files stay readable.

After an intended change, regenerate with:
    UPDATE_GOLDEN=1 TEST_DATABASE=1 pytest tests/test_responses.py
and review the diff of tests/golden/responses.json.
"""
import hashlib
import json
from pathlib import Path

import pytest

from tests import helpers
from tests.helpers import ADMIN, ALICE, ALICE_PAGE, BOB_PAGE, requires_db
from tests import testenv
from tests.testenv import update_golden

GOLDEN = Path(__file__).parent / "golden" / "responses.json"


def _saved() -> dict:
    return json.loads(GOLDEN.read_text()) if GOLDEN.exists() else {}

SEEDED_TEACHERS = {"Alice Adams", "Bob Brown", "Carol Cruz"}


@pytest.fixture(scope="module", autouse=True)
def seeded_db():
    """Golden responses assume the seed data. Write tests that ran earlier
    (test_flows.py) leave the database changed, so reseed first."""
    if helpers.db_dirty and testenv.use_database():
        helpers.reseed()
        helpers.db_dirty = False

# (case name, session before the call, GET paths called in order).
# Only the last call is recorded; earlier ones set up the session.
CASES = [
    ("root", None, ["/"]),
    ("ads_txt", None, ["/ads.txt"]),
    ("sitemap_xml", None, ["/sitemap.xml"]),
    ("get_states", None, ["/api/get_states/"]),
    ("get_counties", None, ["/api/get_counties/Illinois"]),
    ("get_counties_none", None, ["/api/get_counties/Nowhere"]),
    ("get_districts", None, ["/api/get_districts/Illinois/Sangamon"]),
    ("get_districts_none", None, ["/api/get_districts/Illinois/Nowhere"]),
    ("get_schools", None, ["/api/get_schools/Illinois/Sangamon/Springfield District"]),
    ("get_schools_none", None, ["/api/get_schools/Illinois/Sangamon/Nowhere"]),
    ("index_states", None, ["/api/index_states/"]),
    ("index_counties", None, ["/api/index_counties/Illinois"]),
    ("index_counties_none", None, ["/api/index_counties/Nowhere"]),
    ("index_districts", None, ["/api/index_districts/Illinois/Sangamon"]),
    ("index_districts_none", None, ["/api/index_districts/Illinois/Nowhere"]),
    ("index_schools", None, ["/api/index_schools/Illinois/Sangamon/Springfield District"]),
    ("index_schools_none", None, ["/api/index_schools/Illinois/Sangamon/Nowhere"]),
    ("teacher_of_the_day", None, ["/api/teacher_of_the_day"]),
    ("random_teacher", None, ["/api/random_teacher/"]),
    ("teacher_page", None, ["/teacher/alice1234"]),
    ("teacher_page_missing", None, ["/teacher/nobody"]),
    ("teacher_page_owner_welcome", ALICE, ["/teacher/alice1234?welcome=1"]),
    ("teacher_qr", None, ["/teacher/alice1234/qr.svg"]),
    ("teacher_qr_missing", None, ["/teacher/nobody/qr.svg"]),
    ("teacher_flyer", None, ["/teacher/alice1234/flyer"]),
    ("teacher_flyer_missing", None, ["/teacher/nobody/flyer"]),
    ("school_page", None, ["/schools/1-lincoln-elementary", "/schools/2-douglas-middle"]),
    ("school_redirect_or_missing", None, ["/schools/1", "/schools/1-old-name", "/schools/999999", "/schools/abc"]),
    ("teacher_info_no_session", None, ["/api/get_teacher_info/"]),
    ("teacher_info", ALICE_PAGE, ["/api/get_teacher_info/"]),
    ("teacher_url", ALICE_PAGE, ["/api/teacher_url/"]),
    ("teacher_url_no_session", None, ["/api/teacher_url/"]),
    ("forum_posts", None, ["/forum/get_posts"]),
    ("forum_post", None, ["/forum/get_post?post_id=1"]),
    ("forum_post_missing", None, ["/forum/get_post?post_id=999"]),
    ("forum_comments", None, ["/forum/comments/1/"]),
    ("forum_comments_missing", None, ["/forum/comments/999/"]),
    ("promo_info_empty", None, ["/promo/get_promo_info/"]),
    ("promo_token", None, ["/seattlewolf"]),
    ("promo_info_after_token", None, ["/seattlewolf", "/promo/get_promo_info/"]),
    ("promo_unknown_token", None, ["/notapartner"]),
    ("profile_logged_out", None, ["/api/profile/"]),
    ("profile_teacher", ALICE, ["/api/profile/"]),
    ("profile_admin", ADMIN, ["/api/profile/"]),
    ("myinfo_logged_out", None, ["/profile/myinfo/"]),
    ("myinfo_teacher", ALICE, ["/profile/myinfo/"]),
    ("myinfo_admin", ADMIN, ["/profile/myinfo/"]),
    ("check_access_logged_out", ALICE_PAGE, ["/api/check_access_teacher/"]),
    ("check_access_own_page", {**ALICE, **ALICE_PAGE}, ["/api/check_access_teacher/"]),
    ("check_access_other_page", {**ALICE, **BOB_PAGE}, ["/api/check_access_teacher/"]),
    ("check_access_admin", {**ADMIN, **ALICE_PAGE}, ["/api/check_access_teacher/"]),
    ("validation_list_logged_out", None, ["/api/validation_list/"]),
    ("validation_list_teacher", ALICE, ["/api/validation_list/"]),
    ("validation_list_admin", ADMIN, ["/api/validation_list/"]),
    # /api/v1 (S-1): no session browsing state; errors are JSON.
    ("v1_states", None, ["/api/v1/locations/states"]),
    ("v1_states_with_teachers", None, ["/api/v1/locations/states?has_teachers=true"]),
    ("v1_counties", None, ["/api/v1/locations/counties?state=Illinois"]),
    ("v1_counties_none", None, ["/api/v1/locations/counties?state=Nowhere"]),
    ("v1_districts", None, ["/api/v1/locations/districts?state=Illinois&county=Sangamon"]),
    ("v1_schools", None, ["/api/v1/locations/schools?state=Illinois&county=Sangamon&district=Springfield District"]),
    ("v1_schools_with_teachers", None,
     ["/api/v1/locations/schools?state=Illinois&county=Sangamon&district=Springfield District&has_teachers=true"]),
    ("v1_teachers_in_school", None,
     ["/api/v1/teachers?state=Illinois&county=Sangamon&district=Springfield District&school=Lincoln Elementary"]),
    ("v1_teachers_none", None, ["/api/v1/teachers?state=Nowhere"]),
    ("v1_featured", None, ["/api/v1/teachers/featured"]),
    ("v1_random", None, ["/api/v1/teachers/random"]),
    ("v1_teacher", None, ["/api/v1/teachers/alice1234"]),
    ("v1_teacher_own", ALICE, ["/api/v1/teachers/alice1234"]),
    ("v1_teacher_other", ALICE, ["/api/v1/teachers/bob5678"]),
    ("v1_teacher_missing", None, ["/api/v1/teachers/nobody"]),
    ("v1_teacher_image_none", None, ["/api/v1/teachers/alice1234/image"]),
    ("v1_me_logged_out", None, ["/api/v1/me"]),
    ("v1_me_teacher", ALICE, ["/api/v1/me"]),
    ("v1_my_profile_teacher", ALICE, ["/api/v1/me/teacher-profile"]),
    ("v1_my_profile_admin", ADMIN, ["/api/v1/me/teacher-profile"]),
    ("v1_pending_logged_out", None, ["/api/v1/pending-teachers"]),
    ("v1_pending_teacher", ALICE, ["/api/v1/pending-teachers"]),
    ("v1_pending_admin", ADMIN, ["/api/v1/pending-teachers"]),
    ("v1_forum_posts", None, ["/api/v1/forum/posts"]),
    ("v1_forum_post", None, ["/api/v1/forum/posts/1"]),
    ("v1_forum_post_missing", None, ["/api/v1/forum/posts/999"]),
    ("v1_forum_comments", None, ["/api/v1/forum/posts/1/comments"]),
    ("v1_validation_log_admin", ADMIN, ["/api/v1/admin/validation-log"]),
    ("v1_validation_log_teacher", ALICE, ["/api/v1/admin/validation-log"]),
    # SGO: the public state list, and the admin queue (403 for a teacher).
    ("sgo_states_old", None, ["/api/sgo/get_approved_states/"]),
    ("v1_sgo_states", None, ["/api/v1/sgo/states"]),
    ("sgo_buckets_old", ADMIN, ["/api/sgo/admin/buckets/"]),
    ("sgo_buckets_logged_out", None, ["/api/sgo/admin/buckets/"]),
    ("sgo_applications_admin", ADMIN, ["/api/sgo/admin/applications/"]),
    ("sgo_applications_teacher", ALICE, ["/api/sgo/admin/applications/"]),
    ("sgo_document_missing", ADMIN, ["/api/sgo/admin/applications/999/document/"]),
    ("sgo_document_teacher", ALICE, ["/api/sgo/admin/applications/999/document/"]),
    ("sgo_applications_old", ADMIN, ["/api/sgo/admin/applications/?status=approved"]),
    ("sgo_document_old", ADMIN, ["/api/sgo/admin/applications/1/document/"]),
    ("v1_sgo_buckets", ADMIN, ["/api/v1/admin/sgo/buckets"]),
    ("v1_sgo_buckets_teacher", ALICE, ["/api/v1/admin/sgo/buckets"]),
    ("v1_sgo_applications", ADMIN, ["/api/v1/admin/sgo/applications"]),
    ("v1_sgo_applications_il_approved", ADMIN, ["/api/v1/admin/sgo/applications?state=il&status=approved"]),
    ("v1_sgo_applications_bad_status", ADMIN, ["/api/v1/admin/sgo/applications?status=lost"]),
    ("v1_sgo_document", ADMIN, ["/api/v1/admin/sgo/applications/1/document"]),
    ("v1_sgo_document_missing", ADMIN, ["/api/v1/admin/sgo/applications/999/document"]),
    ("v1_sgo_document_logged_out", None, ["/api/v1/admin/sgo/applications/1/document"]),
    ("sgo_admin_states", ADMIN, ["/api/sgo/admin/states/"]),
    ("sgo_admin_states_teacher", ALICE, ["/api/sgo/admin/states/"]),
    # Pages (FE3): drawn by the server. A page that needs a login sends
    # visitors to /login?next=...; one for another role answers 403.
    ("page_donate", None, ["/donate"]),
    ("page_about", None, ["/about"]),
    ("page_contact", None, ["/contact"]),
    ("page_partners", None, ["/partners"]),
    ("page_terms", None, ["/terms"]),
    ("page_wishlist_setup", None, ["/wishlist-setup"]),
    ("page_login", None, ["/login"]),
    ("page_register", None, ["/register"]),
    ("page_forgot_password", None, ["/forgot-password"]),
    ("page_reset_password", None, ["/reset-password?token=abc"]),
    ("page_forum", None, ["/forum"]),
    ("page_forum_post", None, ["/forum/posts/1"]),
    ("page_forum_post_missing", None, ["/forum/posts/999"]),
    ("page_root_teacher", ALICE, ["/"]),
    ("page_root_admin", ADMIN, ["/"]),
    ("page_root_partner", None, ["/?partner=seattlewolf"]),
    ("page_teacher_own", ALICE, ["/teacher/alice1234"]),
    ("page_my_page_logged_out", None, ["/account/my-page"]),
    ("page_my_page_teacher", ALICE, ["/account/my-page"]),
    ("page_my_page_admin", ADMIN, ["/account/my-page"]),
    ("page_password", ALICE, ["/account/password"]),
    ("page_new_page", ALICE, ["/account/new-page"]),
    ("page_edit_page", ALICE, ["/account/edit-page"]),
    ("page_edit_page_logged_out", None, ["/account/edit-page"]),
    ("page_forum_new", ALICE, ["/forum/new"]),
    ("page_validation_teacher", ALICE, ["/validation"]),
    ("page_admin_teacher", ALICE, ["/admin"]),
    ("page_admin_admin", ADMIN, ["/admin"]),
    ("robots_txt", None, ["/robots.txt"]),
    # Old addresses answer 301 and keep the query string. The SGO pages stay
    # files under pages/ until Slice 4 templates them.
    ("old_page", None, ["/pages/reset_password.html?token=abc"]),
    ("old_post_page", None, ["/pages/post.html?id=1"]),
    ("old_teacher_page", ALICE_PAGE, ["/pages/teacher.html"]),
    ("old_teacher_page_no_session", None, ["/pages/teacher.html"]),
    ("sgo_page_file", None, ["/pages/sgo_home.html"]),
    ("sgo_page_unknown", None, ["/pages/sgo_nope.html"]),
]

# Every /pages/<name>.html redirect is one loop in pages.py; old_page stands for all.
OLD_PAGE_NAMES = ["homepage", "index", "about", "contact", "partners", "terms_conditions", "wishlist_setup",
                  "login", "register", "forgot", "reset_password", "update_password", "create", "edit_teacher",
                  "validation", "admin", "forum", "create_post", "404", "403"]

def _digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def record(response, session: dict) -> dict:
    content_type = response.headers.get("content-type", "")
    if "application/json" in content_type:
        body = response.json()
    elif content_type.startswith("text/plain") and len(response.content) < 2000:
        body = response.text
    else:
        body = _digest(response.content)
    result = {
        "status": response.status_code,
        "content_type": content_type,
        "location": response.headers.get("location"),
        "body": body,
        "session": session,
    }
    return result


def normalize(name: str, result: dict) -> dict:
    # NEWID() picks any teacher: check it is a seeded one, then fix the
    # value so the golden file stays stable.
    if name == "random_teacher" and result["status"] == 200:
        assert result["body"]["name"] in SEEDED_TEACHERS
        for key in ("name", "state", "county", "district", "school"):
            result["body"][key] = f"<random teacher {key}>"
            if key in result["session"] or key == "name":
                session_key = "teacher" if key == "name" else key
                result["session"][session_key] = f"<random teacher {key}>"
    if name == "v1_random" and result["status"] == 200:
        assert result["body"]["name"] in SEEDED_TEACHERS
        result["body"] = {key: f"<random teacher {key}>" for key in result["body"]}
    return result


@requires_db
@pytest.mark.parametrize("name,session,paths", CASES, ids=[c[0] for c in CASES])
def test_get_response_matches_golden(name, session, paths):
    c = helpers.client(session)
    for path in paths:
        response = c.get(path)
    actual = normalize(name, record(response, helpers.session_of(c)))

    if update_golden():
        saved = _saved()
        saved[name] = actual
        GOLDEN.write_text(json.dumps(saved, indent=2, sort_keys=True) + "\n")
    assert actual == _saved().get(name), f"Response for {name} differs from responses.json"


def test_no_stale_saved_responses():
    """Every saved response belongs to a case in CASES."""
    assert sorted(_saved().keys() - {c[0] for c in CASES}) == []


def test_every_get_route_has_a_case():
    """A new GET route should get a golden case too."""
    routes = (Path(__file__).parent / "golden" / "routes.txt").read_text().splitlines()
    get_routes = {line.split(" ", 1)[1] for line in routes if line.startswith("GET ")}
    covered = {
        "/": "root", "/ads.txt": "ads_txt", "/sitemap.xml": "sitemap_xml",
        "/api/get_states/": "get_states", "/api/get_counties/{state}": "get_counties",
        "/api/get_districts/{state}/{county}": "get_districts",
        "/api/get_schools/{state}/{county}/{district}": "get_schools",
        "/api/index_states/": "index_states", "/api/index_counties/{state}": "index_counties",
        "/api/index_districts/{state}/{county}": "index_districts",
        "/api/index_schools/{state}/{county}/{district}": "index_schools",
        "/api/teacher_of_the_day": "teacher_of_the_day",
        "/api/random_teacher/": "random_teacher", "/teacher/{url_id}": "teacher_page",
        "/teacher/{url_id}/qr.svg": "teacher_qr", "/teacher/{url_id}/flyer": "teacher_flyer",
        "/schools/{school_ref}": "school_page",
        "/api/get_teacher_info/": "teacher_info", "/api/teacher_url/": "teacher_url",
        "/forum/get_posts": "forum_posts", "/forum/get_post": "forum_post",
        "/forum/comments/{post_id}/": "forum_comments",
        "/promo/get_promo_info/": "promo_info_empty",
        "/{token}": "promo_token",
        "/api/profile/": "profile_teacher", "/profile/myinfo/": "myinfo_teacher",
        "/api/check_access_teacher/": "check_access_own_page",
        "/api/validation_list/": "validation_list_admin",
        "/api/v1/locations/states": "v1_states", "/api/v1/locations/counties": "v1_counties",
        "/api/v1/locations/districts": "v1_districts", "/api/v1/locations/schools": "v1_schools",
        "/api/v1/teachers": "v1_teachers_in_school", "/api/v1/teachers/featured": "v1_featured",
        "/api/v1/teachers/random": "v1_random", "/api/v1/teachers/{url_id}": "v1_teacher",
        "/api/v1/teachers/{url_id}/image": "v1_teacher_image_none", "/api/v1/me": "v1_me_teacher",
        "/api/v1/me/teacher-profile": "v1_my_profile_teacher", "/api/v1/pending-teachers": "v1_pending_admin",
"/api/v1/forum/posts": "v1_forum_posts",
        "/api/v1/forum/posts/{post_id}": "v1_forum_post", "/api/v1/forum/posts/{post_id}/comments": "v1_forum_comments",
        "/api/v1/admin/validation-log": "v1_validation_log_admin",
        "/api/sgo/get_approved_states/": "sgo_states_old", "/api/v1/sgo/states": "v1_sgo_states",
        "/api/sgo/admin/buckets/": "sgo_buckets_old", "/api/sgo/admin/applications/": "sgo_applications_old",
        "/api/sgo/admin/applications/{application_id}/document/": "sgo_document_old",
        "/api/v1/admin/sgo/buckets": "v1_sgo_buckets", "/api/v1/admin/sgo/applications": "v1_sgo_applications",
        "/api/v1/admin/sgo/applications/{application_id}/document": "v1_sgo_document",
        "/api/sgo/admin/states/": "sgo_admin_states",
        "/robots.txt": "robots_txt",
        "/donate": "page_donate", "/about": "page_about", "/contact": "page_contact", "/partners": "page_partners",
        "/terms": "page_terms", "/wishlist-setup": "page_wishlist_setup", "/login": "page_login",
        "/register": "page_register", "/forgot-password": "page_forgot_password",
        "/reset-password": "page_reset_password", "/forum": "page_forum", "/forum/posts/{post_id}": "page_forum_post",
        "/account/my-page": "page_my_page_teacher", "/account/password": "page_password",
        "/account/new-page": "page_new_page", "/account/edit-page": "page_edit_page", "/forum/new": "page_forum_new",
        "/validation": "page_validation_teacher", "/admin": "page_admin_admin",
        "/pages/post.html": "old_post_page", "/pages/teacher.html": "old_teacher_page",
        "/pages/sgo_{name}.html": "sgo_page_file",
        **{f"/pages/{name}.html": "old_page" for name in OLD_PAGE_NAMES},
    }
    case_names = {c[0] for c in CASES}
    assert get_routes == set(covered), sorted(get_routes ^ set(covered))
    assert set(covered.values()) <= case_names
