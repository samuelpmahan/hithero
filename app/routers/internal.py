"""Internal endpoint that the scheduler calls to start a scheduled job.

The scheduler is .github/workflows/scheduled-jobs.yml (GitHub Actions).

    POST /api/v1/internal/jobs/{name}     header  x-secret-key: <INTERNAL_JOB_SECRET>

name is one of the keys of services.jobs.JOBS. The job runs after the
response is sent, so the cron service gets its answer straight away; how
the job went is in the app log.

The four old /internal/run-*-job paths still work, so the cron-job.org
schedules keep running until they are switched off. Once the GitHub
schedule has run for a week, remove the old paths.
"""
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from app.dependencies import verify_cronjob_request
from app.services.jobs import JOBS, run_job

router = APIRouter(dependencies=[Depends(verify_cronjob_request)])


@router.post("/api/v1/internal/jobs/{name}")
def start_job(name: str, background: BackgroundTasks):
    if name not in JOBS:
        raise HTTPException(status_code=404, detail=f"No job named {name!r}")
    background.add_task(run_job, name)
    return {"status": f"{name} job started"}


# Old paths, kept until the cron-job.org schedules are moved to /api/v1/internal/jobs/{name}.
OLD_PATHS = {
    "daily": "teacher-of-the-day",
    "tuesday": "profile-reminders",
    "wednesday": "district-validation-digest",
    "thursday": "validation-reminders",
}


def _old_path(day: str, name: str):
    def start_job_old_path(background: BackgroundTasks):
        background.add_task(run_job, name)
        return {"status": f"{day} job started"}
    return start_job_old_path


for _day, _name in OLD_PATHS.items():
    router.add_api_route(f"/internal/run-{_day}-job", _old_path(_day, _name), methods=["POST"], include_in_schema=False)
