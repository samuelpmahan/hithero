"""BE1-5: saved subject, recipients, HTML and plain text for all 8 emails.

BE5-1 merges the 8 email functions into one sender; the wording must
survive. Each test triggers one email with the Azure client replaced by
a fake (tests/helpers.py) and compares with its entry in
tests/golden/emails.json: sender, recipients, subject, plain text, and
the HTML body (one list item per line, so diffs stay readable).

After an intended wording change, regenerate with:
    UPDATE_GOLDEN=1 TEST_DATABASE=1 pytest tests/test_emails.py
and review the diff of tests/golden/emails.json.
"""
import json
from pathlib import Path

from tests import helpers
from tests.helpers import no_profile_teacher, outbox, requires_db  # noqa: F401  (fixture)
from tests.testenv import update_golden

GOLDEN = Path(__file__).parent / "golden" / "emails.json"
FIXED_TOKEN = "TEST-RESET-TOKEN"


def check_golden(name: str, messages: list[dict]) -> None:
    assert messages, f"{name}: no email was sent"
    meta = [
        {
            "sender": m["senderAddress"],
            "to": [r["address"] for r in m["recipients"]["to"]],
            "subject": m["content"]["subject"],
            "plain_text": m["content"]["plainText"],
        }
        for m in messages
    ]
    # Every message of one kind uses the same HTML template; keep the first.
    html = messages[0]["content"]["html"]

    actual = {"messages": meta, "html": html.splitlines()}
    if update_golden():
        saved = json.loads(GOLDEN.read_text(encoding="utf-8")) if GOLDEN.exists() else {}
        saved[name] = actual
        GOLDEN.write_text(json.dumps(saved, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    expected = json.loads(GOLDEN.read_text(encoding="utf-8")).get(name, {})
    assert actual["messages"] == expected.get("messages"), f"{name}: subject, recipients or text changed"
    assert actual["html"] == expected.get("html"), f"{name}: HTML changed"


def test_registration_email(outbox):
    from app.services import emailer

    emailer.send_registration_email("new.teacher@example.com")
    check_golden("registration", outbox.sent)


def test_validation_email(outbox):
    from app.services import emailer

    emailer.send_validation_email("new.teacher@example.com")
    check_golden("validation", outbox.sent)


def test_teacher_of_the_day_email(outbox):
    from app.services import emailer

    emailer.send_teacher_of_the_day_email("alice@example.com", "Alice Adams", "alice1234")
    check_golden("teacher_of_the_day", outbox.sent)
    # A share kit: our page and its flyer, never a tagged Amazon link (Amazon's email rule).
    body = outbox.sent[0]["content"]["plainText"]
    assert "https://www.helpteachers.net/teacher/alice1234/flyer" in body
    assert "amazon" not in body.lower()


def test_contact_us_email(outbox):
    c = helpers.client()
    response = c.post("/api/contact_us/", data={
        "name": "Jo <b>Parent</b>", "email": "jo@example.com",
        "subject": "Question", "message": "How do I <i>donate</i>?",
        "recaptcha_response": "ok",
    })
    assert response.status_code == 200
    check_golden("contact_us", outbox.sent)


@requires_db
def test_pending_validation_email(outbox):
    """Wednesday job: tells teachers in a district who is waiting."""
    from app.services import jobs

    jobs.run_job("district-validation-digest")
    outbox.sent.sort(key=lambda m: m["recipients"]["to"][0]["address"])
    check_golden("pending_validation", outbox.sent)


@requires_db
def test_profile_reminder_email(outbox, no_profile_teacher):
    """Tuesday job: validated users who have not made a profile (admins left out)."""
    from app.services import jobs

    jobs.run_job("profile-reminders")
    check_golden("profile_reminder", outbox.sent)


@requires_db
def test_validation_reminder_email(outbox):
    """Thursday job: registered users still waiting for validation."""
    from app.services import jobs

    jobs.run_job("validation-reminders")
    check_golden("validation_reminder", outbox.sent)


@requires_db
def test_password_reset_email(outbox, monkeypatch):
    from app import database
    from app import models
    from app.passwords import hash_reset_token
    from app.services import accounts

    monkeypatch.setattr(accounts.secrets, "token_urlsafe", lambda n: FIXED_TOKEN)
    c = helpers.client()
    response = c.post("/profile/forgot_password/", data={"email": "bob@example.com"})
    assert response.status_code == 200
    try:
        check_golden("password_reset", outbox.sent)
    finally:
        # Leave the seeded database as it was for other tests.
        db = database.SessionLocal()
        db.query(models.PasswordResetToken).filter(
            models.PasswordResetToken.token == hash_reset_token(FIXED_TOKEN)).delete()
        db.commit()
        db.close()


def test_user_values_are_escaped_in_html_only(outbox):
    """BE5-1: values from users are HTML-escaped; our own text and the plain text are not."""
    from app.services import emailer

    emailer.send_teacher_of_the_day_email("t@example.com", "<b>Ann</b> & Co", "ann<1>")
    message = outbox.sent[0]["content"]
    assert "&lt;b&gt;Ann&lt;/b&gt; &amp; Co" in message["html"]
    assert "ann&lt;1&gt;" in message["html"]
    assert "You've been chosen" in message["html"]  # our text goes in unescaped
    assert message["plainText"].startswith("Dear <b>Ann</b> & Co,")
