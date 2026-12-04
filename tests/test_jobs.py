"""BE5-3: the one jobs route and how a job run is logged."""
import logging

import pytest

from tests import helpers
from tests.helpers import fresh_db, outbox, requires_db  # noqa: F401  (fixtures)

SECRET = {"x-secret-key": "test-job-secret"}


@pytest.mark.parametrize("headers", [{}, {"x-secret-key": "wrong"}])
def test_jobs_need_the_secret(headers):
    c = helpers.client()
    assert c.post("/api/v1/internal/jobs/profile-reminders", headers=headers).status_code == 403
    assert c.post("/internal/run-tuesday-job", headers=headers).status_code == 403


def test_unknown_job_is_404():
    assert helpers.client().post("/api/v1/internal/jobs/nope", headers=SECRET).status_code == 404


@requires_db
def test_job_runs_after_the_answer_and_logs_its_outcome(fresh_db, caplog):
    outbox = fresh_db
    caplog.set_level(logging.INFO, logger="app.services.jobs")
    r = helpers.client().post("/api/v1/internal/jobs/profile-reminders", headers=SECRET)
    assert r.json() == {"status": "profile-reminders job started"}
    assert outbox.sent  # the TestClient runs background tasks before returning
    assert "Job profile-reminders started" in caplog.text
    assert "Job profile-reminders finished" in caplog.text


@requires_db
def test_old_paths_still_start_their_job(fresh_db):
    outbox = fresh_db
    r = helpers.client().post("/internal/run-thursday-job", headers=SECRET)
    assert r.json() == {"status": "thursday job started"}
    assert outbox.sent


def test_a_failing_job_is_logged_not_raised(monkeypatch, caplog):
    from app.services import jobs

    class FakeSession:
        def rollback(self):
            pass

        def close(self):
            pass

    def broken(db):
        raise RuntimeError("boom")

    monkeypatch.setattr(jobs, "SessionLocal", FakeSession)
    monkeypatch.setitem(jobs.JOBS, "broken", broken)
    assert jobs.run_job("broken") is False
    assert "Job broken failed" in caplog.text and "boom" in caplog.text


def test_github_schedule_covers_every_job():
    """.github/workflows/scheduled-jobs.yml starts every job in JOBS, and its
    cron lines and its schedule-to-job case list agree."""
    import re
    from pathlib import Path

    from app.services.jobs import JOBS

    text = (Path(__file__).parents[1] / ".github/workflows/scheduled-jobs.yml").read_text()
    crons = dict(re.findall(r'- cron: "([^"]+)"\s+# ([\w-]+)', text))
    cases = dict(re.findall(r'^\s+"([^"]+)"\)\s+job=([\w-]+) ;;', text, re.M))
    options = set(re.findall(r"^\s+- ([\w-]+)$", text, re.M))
    assert set(crons.values()) == set(JOBS)
    assert cases == {cron: name for cron, name in crons.items()}
    assert set(JOBS) <= options
