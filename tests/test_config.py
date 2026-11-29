"""BE2-3: settings load once, in one place, and fail early."""
import os
import subprocess
import sys

from tests.testenv import ROOT


def test_missing_secret_key_fails_at_startup_and_names_it():
    env = {k: v for k, v in os.environ.items() if k.upper() != "SECRET_KEY"}
    result = subprocess.run(
        [sys.executable, "-c", "import app.config"],
        cwd=ROOT / "tests",  # no .env file here
        env={**env, "PYTHONPATH": str(ROOT)},
        capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "secret_key" in result.stderr.lower()


def test_environment_is_read_only_in_config():
    offenders = [
        str(p.relative_to(ROOT)) for p in (ROOT / "app").rglob("*.py")
        if p.name != "config.py" and ("os.getenv" in (text := p.read_text(encoding="utf-8")) or "os.environ" in text)
    ]
    assert offenders == []
