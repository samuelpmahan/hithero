"""Admin reports: the teacher contact list as a PDF."""
import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.repositories import teachers, users
from app.services.errors import NotFound

TABLE_STYLE = TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ('FONTSIZE', (0, 0), (-1, -1), 9),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f2f2")]),
    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ('TOPPADDING', (0, 0), (-1, -1), 4),
    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
])


def teacher_rows(db: Session, state, county=None, district=None, school=None) -> list[list[str]]:
    """Header plus one [name, school, email, phone] row per matching teacher."""
    found = teachers.report_rows(db, state, county, district, school)
    if not found:
        raise NotFound("No teachers found with the specified criteria.")
    contacts = {c.id: c for c in users.contacts_by_id(db, [t.regUserID for t in found])}
    rows = [["Name", "School", "Email", "Phone"]]
    for t in found:
        contact = contacts.get(t.regUserID)
        rows.append([
            t.name or "",
            t.school or "",
            contact.email if contact else "N/A",
            contact.phone_number if contact else "N/A",
        ])
    return rows


def teacher_report_pdf(db: Session, state, county=None, district=None, school=None) -> io.BytesIO:
    """The report as an in-memory PDF, ready to stream."""
    table = Table(teacher_rows(db, state, county, district, school), repeatRows=1)
    table.setStyle(TABLE_STYLE)
    buffer = io.BytesIO()
    styles = getSampleStyleSheet()
    SimpleDocTemplate(buffer, pagesize=letter).build(
        [Paragraph("Teacher Report", styles['Title']), Spacer(1, 12), table]
    )
    buffer.seek(0)
    return buffer
