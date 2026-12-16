from backend.app.models.entities import Job
from backend.app.models.v3 import SchedulerJob, SchedulerEvent
from .admission_control import validate


def enqueue(
    session, owner, kind, config, memory_bytes, priority=0, estimated_seconds=60, max_retries=1, deadline=None
):
    validate(memory_bytes, estimated_seconds, max_retries, priority, deadline)
    if kind not in {
        "training",
        "benchmark",
        "evaluation",
        "optimization",
        "profiler",
        "transformer_train",
        "attention_benchmark",
        "regression",
    }:
        raise ValueError("No registered executor for job kind")
    job = Job(owner=owner, kind=kind, config=config)
    session.add(job)
    session.flush()
    session.add(
        SchedulerJob(
            job_id=job.id,
            memory_bytes=memory_bytes,
            priority=priority,
            estimated_seconds=estimated_seconds,
            max_retries=max_retries,
            deadline=deadline,
        )
    )
    session.add(SchedulerEvent(job_id=job.id, event="ENQUEUED", detail={}))
    session.flush()
    return job
