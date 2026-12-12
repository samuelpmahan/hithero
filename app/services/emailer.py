"""Email sending: one templated sender, the Azure client, and every email type the site sends.

Every email goes through send_templated_email(). It fills the HTML template
(app/templates/emails/base.html) with Jinja2, builds the plain-text version,
and hands both to send_email(), the only place that talks to Azure.

Message bodies are written as text with {placeholders}. The text itself is
ours and goes in as written; the values filled into the placeholders (names,
url_ids, districts...) come from users, so they are HTML-escaped in the HTML
version. The recipient name is escaped the same way by the template.
"""
import logging

from azure.communication.email import EmailClient
from jinja2 import Environment, FileSystemLoader
from markupsafe import Markup

from app.config import settings
from app.utils import site_url, teacher_url

logger = logging.getLogger(__name__)

_templates = Environment(loader=FileSystemLoader("app/templates/emails"), autoescape=True)

SIGN_OFF = "Best regards,\nHomeroom Heroes Team\nhomeroom.heroes.contact@gmail.com"
QUESTIONS = "If you have any questions or need assistance, please do not hesitate to contact us.\n\n"


def send_email(recipient_email: str, subject: str, html_message: str, plain_message: str):
    """Sends one email through Azure Communication Services. Returns True on success.

    A failed send is logged and returns False instead of raising, so a broken
    email never breaks the request or job that triggered it.
    """
    try:
        client = EmailClient.from_connection_string(settings.azure_email_connection_string)
        message = {
            "senderAddress": settings.azure_email_sender,
            "recipients": {"to": [{"address": recipient_email}]},
            "content": {"subject": subject, "html": html_message, "plainText": plain_message},
        }
        result = client.begin_send(message).result()
        logger.info(f"Azure email sent: {result}")
        return True
    except Exception as ex:
        logger.error(f"Azure email error: {ex!r}")
        return False


def send_templated_email(recipient_email: str, subject: str, recipient_name: str, message_body: str,
                         *, closing: str = SIGN_OFF, plain_message: str | None = None, **values):
    """Fills the email template and sends it.

    message_body is our own text with {placeholders}; **values fill them.
    plain_message replaces the default plain text ("Dear <name>, <body>, <closing>").
    """
    html_body = Markup(message_body).format(**values)  # escapes the values, not our text
    html_message = _templates.get_template("base.html").render(
        recipient_name=recipient_name, message_body=html_body
    )
    if plain_message is None:
        plain_message = f"Dear {recipient_name},\n\n{message_body.format(**values)}\n\n{closing}"
    return send_email(recipient_email, subject, html_message, plain_message)


def send_registration_email(recipient_email: str):
    send_templated_email(
        recipient_email, "Registration successful", recipient_email,
        "Thank you for registering with us! Once you are validated by a "
        "fellow teacher in your district or one of us here at Homeroom Heroes, "
        "you will be able to create your profile and start receiving support.",
    )


def send_validation_email(recipient_email: str):
    send_templated_email(
        recipient_email, "Validation Notification", recipient_email,
        "We are pleased to inform you that your registration with us has been "
        "successfully validated! You may now log in and create your profile "
        "to start receiving support.",
        closing=QUESTIONS + SIGN_OFF,
    )


def send_teacher_of_the_day_email(recipient_email: str, recipient_name: str, url_id: str):
    """Congratulations, plus a share kit: today is the day families are most likely to look.
    The links go to the teacher's page on our site, never straight to Amazon (Amazon's
    Associates rules don't allow our tagged links in email to people who haven't opted in)."""
    send_templated_email(
        recipient_email, "🎉 You're Today's Homeroom Hero!", recipient_name,
        "Congratulations! You've been chosen as today's 'Teacher of the Day' at Homeroom Heroes! "
        "Your profile is featured on our homepage today, so this is the best day to share it.\n\n"
        "Copy this into your class newsletter or parent group:\n\n"
        "\"Our class is today's Teacher of the Day on Homeroom Heroes! If you'd like to help "
        "our classroom, you can see our wishlist here: {link}\"\n\n"
        "Want a QR code for a slide or your classroom door? Print a flyer here: {flyer}\n\n"
        "Your page: {link}",
        link=teacher_url(url_id), flyer=teacher_url(url_id) + "/flyer",
    )


def send_profile_reminder_email(recipient_email: str):
    send_templated_email(
        recipient_email, "Reminder: Complete Your Homeroom Heroes Profile!", recipient_email,
        "You're almost there! Your registration with us has been "
        "successfully validated, but you haven't created your profile yet. "
        "Please log in and complete your profile to start receiving support from our community.\n"
        "{link}",
        closing=QUESTIONS + SIGN_OFF, link=site_url("/pages/login.html"),
    )


def send_validation_reminder_email(recipient_email: str):
    send_templated_email(
        recipient_email, "Reminder: Complete Your Homeroom Heroes Validation!", recipient_email,
        "Thanks for signing up! We noticed you haven't been validated yet. "
        "Please reach back out to us at homeroom.heroes.contact@gmail.com to complete your validation process.",
    )


def send_pending_validation_email(recipient_email: str, district: str, teacher_lines: list[str]):
    """Weekly note to a district's validated teachers listing who is waiting for validation."""
    send_templated_email(
        recipient_email, f"Pending Teachers in {district} Need Validation", recipient_email,
        "Hello,\n\n"
        "The following teachers in {district} are waiting to be validated:\n\n"
        "{teachers}"
        "\n\nPlease log in to validate them.\n\n"
        "Thank you!",
        district=district, teachers="\n".join(teacher_lines),
    )


def send_password_reset_email(recipient_email: str, reset_link: str):
    send_templated_email(
        recipient_email, "Password Reset Request", recipient_email,
        "We received a request to reset your password. "
        "Click the link below to reset it (expires in 1 hour):\n\n"
        "{reset_link}\n\n"
        "If you did not request this, you can ignore this email.",
        plain_message=f"Dear {recipient_email},\n\nReset your password here: {reset_link}\n\nExpires in 1 hour.",
        reset_link=reset_link,
    )


def send_contact_email(name: str, email: str, subject: str, message: str):
    """Forwards the contact form to the team. The values go in as typed: the HTML
    version escapes them (so tags show as text), the plain text needs no escaping."""
    name, email, message = name.strip(), email.strip(), message.strip()
    subject = " ".join(subject.split())  # one line
    send_templated_email(
        "homeroom.heroes.contact@gmail.com", subject, "Homeroom Heroes Team",
        "Message from {name} ({email}):\n\n{message}",
        plain_message=f"Subject: {subject}\nMessage from {name} ({email}):\n\n{message}",
        name=name, email=email, message=message,
    )
