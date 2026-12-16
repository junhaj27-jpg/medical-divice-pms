import time
from sqlalchemy import select
from backend.app.models.entities import Job
from backend.app.models.v3 import GPUReservation, SchedulerJob, SchedulerEvent
from .resource_manager import release


def recover(session, now=None, worker_stopped=False):
    """Expired leases are quarantined until the caller confirms the worker has stopped.

    A dead heartbeat alone cannot prove CUDA memory is free. This conservative gate
    prevents overcommit when a paused worker later resumes.
    """
    now = time.time() if now is None else now
    rows = session.scalars(
        select(GPUReservation).where(
            GPUReservation.kind == "LEASE", GPUReservation.state == "ACTIVE", GPUReservation.expires_at <= now
        )
    ).all()
    recovered = []
    for row in rows:
        job = session.get(Job, row.job_id)
        metadata = session.scalar(select(SchedulerJob).where(SchedulerJob.job_id == row.job_id))
        if not worker_stopped:
            session.add(SchedulerEvent(job_id=row.job_id, event="WORKER_STOP_REQUIRED", detail={}))
            continue
        if release(session, row.lease):
            if job.status in ("RESERVED", "RUNNING"):
                job.status = "QUEUED" if metadata.attempts <= metadata.max_retries else "FAILED"
            metadata.worker, metadata.lease = None, None
            session.add(SchedulerEvent(job_id=job.id, event="RECOVERED", detail={"status": job.status}))
            recovered.append(job.id)
    session.flush()
    return recovered
