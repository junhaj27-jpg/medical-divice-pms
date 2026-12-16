import time
from sqlalchemy import select, update
from backend.app.models.entities import Job
from backend.app.models.v3 import SchedulerJob, SchedulerEvent
from .priority_policy import ordered
from .resource_manager import reserve, release


def acquire(session, gpu_id, worker, policy="priority", previous_owner=None, ttl=60):
    candidates = list(
        session.execute(
            select(Job, SchedulerJob)
            .join(SchedulerJob, SchedulerJob.job_id == Job.id)
            .where(Job.status == "QUEUED")
        )
    )
    for job, metadata in ordered(candidates, policy, previous_owner):
        if metadata.deadline and metadata.deadline <= time.time():
            job.status = "TIMED_OUT"
            session.add(SchedulerEvent(job_id=job.id, event="DEADLINE_EXPIRED", detail={}))
            session.flush()
            continue
        # Savepoint rolls back both claim and capacity when admission loses a race.
        try:
            with session.begin_nested():
                claimed = session.execute(
                    update(Job).where(Job.id == job.id, Job.status == "QUEUED").values(status="RESERVED")
                )
                if claimed.rowcount != 1:
                    continue
                lease = reserve(session, job.id, gpu_id, metadata.memory_bytes, ttl)
                metadata.worker, metadata.lease = worker, lease.lease
                metadata.heartbeat = time.time()
                metadata.attempts += 1
                session.add(
                    SchedulerEvent(
                        job_id=job.id,
                        event="RESERVED",
                        detail={"worker": worker, "gpu_id": gpu_id, "mode": lease.mode},
                    )
                )
                session.flush()
            return job.id, lease.lease
        except RuntimeError:
            continue
    return None


def cancel(session, job_id, owner):
    job = session.get(Job, job_id)
    if not job or job.owner != owner:
        raise ValueError("Job not found")
    metadata = session.scalar(select(SchedulerJob).where(SchedulerJob.job_id == job_id))
    if job.status in {"QUEUED", "RESERVED", "RUNNING"}:
        job.status = "CANCELLED"
        # Running work retains its reservation until worker exit/lease recovery.
        if metadata and metadata.lease and not metadata.worker:
            release(session, metadata.lease)
        session.add(SchedulerEvent(job_id=job_id, event="CANCELLED", detail={}))
    session.flush()
