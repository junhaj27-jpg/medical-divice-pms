import time
from sqlalchemy import select, update
from backend.app.models.v3 import SchedulerJob, GPUReservation
from backend.app.models.entities import Job


def heartbeat(session, job_id, worker, lease, ttl=60):
    if ttl <= 0:
        raise ValueError("Positive lease TTL required")
    metadata = session.scalar(
        select(SchedulerJob).where(
            SchedulerJob.job_id == job_id, SchedulerJob.worker == worker, SchedulerJob.lease == lease
        )
    )
    job = session.get(Job, job_id)
    if not metadata or not job or job.status not in ("RESERVED", "RUNNING"):
        return False
    now = time.time()
    changed = session.execute(
        update(GPUReservation)
        .where(
            GPUReservation.lease == lease, GPUReservation.state == "ACTIVE", GPUReservation.expires_at > now
        )
        .values(expires_at=now + ttl)
    )
    if changed.rowcount != 1:
        return False
    metadata.heartbeat = now
    session.flush()
    return True
