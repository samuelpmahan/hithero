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


SGO_FILES = {"app/sgo_models.py", "app/sgo_schemas.py", "app/repositories/sgo.py", "app/services/sgo.py",
             "app/routers/sgo.py", "app/routers/sgo_admin.py"}


def _app_imports(path):
    """Every `from app... import x` in a file, as module paths (app.x.y and app.x.y.name)."""
    import ast

    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("app"):
            found.add(node.module)
            found.update(f"{node.module}.{a.name}" for a in node.names)
        elif isinstance(node, ast.Import):
            found.update(a.name for a in node.names if a.name.startswith("app"))
    return found


def test_sgo_code_stays_liftable():
    """Dec 2026: the SGO may become its own organisation and app (app/sgo_info.txt).
    SGO files import only SGO modules and the listed shared pieces, and read one
    teacher table (schools, in find_school). Teacher-site files don't import SGO
    code, apart from the wiring listed in sgo_info.txt."""
    sgo_modules = ("app.sgo_models", "app.sgo_schemas", "app.repositories.sgo", "app.services.sgo")
    shared = {
        "app.database", "app.database.get_db", "app.database.Base",
        "app.limiter", "app.limiter.limiter",
        "app.utils", "app.utils.verify_recaptcha",
        "app.dependencies", "app.dependencies.OLD_PATH", "app.dependencies.CurrentUser",
        "app.dependencies.require_admin",
        "app.schemas", "app.schemas.Message",
        "app.services", "app.services.sgo", "app.repositories", "app.repositories.sgo",
        "app.models", "app.models.School",  # the school directory, read only in find_school
    }
    reaching_out = {}
    for f in sorted(SGO_FILES):
        extra = sorted(n for n in _app_imports(ROOT / f)
                       if n not in shared and not n.startswith(sgo_modules) and not n.startswith("app.services.errors"))
        if extra:
            reaching_out[f] = extra
    assert reaching_out == {}
    assert [f for f in sorted(SGO_FILES) if "School" in (ROOT / f).read_text()] == ["app/repositories/sgo.py"]

    wiring = {"app/main.py", "app/models.py", "app/routers/site.py"}  # router include, create_all, sitemap by host
    reaching_in = [str(p.relative_to(ROOT)) for p in APP.rglob("*.py")
                   if str(p.relative_to(ROOT)) not in SGO_FILES | wiring
                   and any("sgo" in n for n in _app_imports(p))]
    assert reaching_in == []
