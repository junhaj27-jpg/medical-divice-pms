"""One job submission path for V1 and V2; optional local CPU development worker."""

from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore
from backend.app.models.entities import Job
from backend.app.core.config import settings

local_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="forge-local-worker")
local_capacity = BoundedSemaphore(4)


def dispatch(identifier):
    from backend.app.workers.tasks import execute

    if settings.local_jobs:
        if not local_capacity.acquire(blocking=False):
            raise RuntimeError("Local job capacity reached")
        try:
            task = local_executor.submit(execute.run, identifier)
            task.add_done_callback(lambda future: local_capacity.release())
            return task
        except Exception:
            local_capacity.release()
            raise
    return execute.apply_async(args=[identifier], task_id=identifier, retry=False)


def submit_job(session, user, kind, config):
    row = Job(owner=user["sub"], kind=kind, config=config)
    session.add(row)
    session.commit()
    try:
        dispatch(row.id)
    except Exception:
        row.status = "BLOCKED"
        row.error = "Queue unavailable; configure Redis/worker or explicit LOCAL_JOBS=true for development"
        session.commit()
    return {c.name: getattr(row, c.name) for c in row.__table__.columns}
