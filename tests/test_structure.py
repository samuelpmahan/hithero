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
    """BE2-4: request handlers take db = Depends(get_db); only the jobs and startup open their own."""
    assert _files_containing("SessionLocal()", allowed=("app/database.py", "app/services/jobs.py", "app/main.py", "app/sessions.py")) == []


def test_no_per_route_catch_alls():
    """BE3-4: routes let unexpected errors reach the one handler in main.py.

    register keeps its catch-all on purpose: the page shows its
    "Registration unsuccessful" message.
    """
    import re

    counts = {
        str(p.relative_to(ROOT)): len(re.findall(r"except Exception", p.read_text(encoding="utf-8")))
        for p in (APP / "routers").glob("*.py")
    }
    assert {f: n for f, n in counts.items() if n} == {"app/routers/auth.py": 1}


def test_async_routes_await_something():
    """BE5-4: a route that calls the database synchronously must be a plain def.

    FastAPI runs plain def routes in a thread pool. An async def route that
    never awaits runs on the event loop, so one slow query freezes every
    other request on that worker.
    """
    import ast

    offenders = []
    for path in (APP / "routers").glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.AsyncFunctionDef) and not any(isinstance(n, ast.Await) for n in ast.walk(node)):
                offenders.append(f"{path.name}:{node.name}")
    assert offenders == []


def test_queries_live_in_repositories():
    """BE2-10: only app/repositories builds queries. Routes and services call
    repository functions instead of using select/insert/update/delete or db.query."""
    import re

    query_code = re.compile(r"from sqlalchemy(\.sql)? import .*\b(select|insert|update|delete|cast)\b|db\.query\(|db\.execute\(")
    offenders = sorted(
        str(p.relative_to(ROOT)) for p in APP.rglob("*.py")
        if "repositories" not in p.parts and p.name not in ("database.py", "models.py")
        and query_code.search(p.read_text(encoding="utf-8"))
    )
    assert offenders == []


def test_importing_the_models_needs_no_database():
    """BE2-5: tables are created at startup (main.py's lifespan), not when models.py is imported."""
    assert "create_all" not in (APP / "models.py").read_text(encoding="utf-8")
    assert "create_all" in (APP / "main.py").read_text(encoding="utf-8")
