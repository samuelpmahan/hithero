"""Helping teachers spread their page: the ready-made message for families and the QR code.

Everything here points at the teacher's page on our site, never straight at
Amazon: Amazon's Associates rules don't allow our tagged links in printed
material or in email to people who haven't opted in, and the page is where
the wishlist button and its disclosure live.
"""
from reportlab.graphics.barcode import qrencoder


def family_message(name: str | None, school: str | None, link: str) -> str:
    """A note a teacher can paste into a parent group, newsletter or text. It asks for
    help with the class's needs and promises nothing in return for clicking."""
    where = f" at {school}" if school else ""
    return (f"Hi families! I've set up a classroom wishlist on Homeroom Heroes for our class{where}. "
            f"If you'd like to help this year, you can see what we need here: {link}\n"
            f"Thank you for supporting our classroom!" + (f"\n{name}" if name else ""))


def qr_svg(text: str, border: int = 4) -> str:
    """A QR code for text as a small SVG: one path, one unit per module, a quiet zone of border modules."""
    code = qrencoder.QRCode(None, qrencoder.QRErrorCorrectLevel.M)
    code.addData(text)
    code.make()
    count = code.getModuleCount()
    dark = "".join(f"M{col + border} {row + border}h1v1h-1z"
                   for row in range(count) for col in range(count) if code.isDark(row, col))
    size = count + 2 * border
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" shape-rendering="crispEdges">'
            f'<rect width="{size}" height="{size}" fill="#fff"/><path d="{dark}" fill="#000"/></svg>')
