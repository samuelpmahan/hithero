"""Checks that the layout rules from the cleanup plan keep holding.

Each test names the ticket that set the rule. They read the source files
only, so they run without a database.
"""
from tests.testenv import ROOT

APP = ROOT / "app"


def _files_containing(text, allowed=()):
    return sorted(
        str(p.relative_to(ROOT)) for p in APP.rglob("*.py")
        if str(p.relative_to(ROOT)) not in allowed and text in p.read_text(encoding="utf-8")
    )


def test_sessions_come_from_get_db():
    """BE2-4: request handlers take db = Depends(get_db); only the jobs open their own."""
    assert _files_containing("SessionLocal()", allowed=("app/database.py", "app/services/jobs.py")) == []
