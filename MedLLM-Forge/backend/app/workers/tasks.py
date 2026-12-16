import asyncio
import json
from celery import Celery
from backend.app.core.config import settings
from backend.app.repositories.db import Session
from backend.app.models.entities import Job, Dataset
from llm.benchmark.runner import benchmark
from llm.evaluation.metrics import quality
from sqlalchemy import update

celery = Celery("forge", broker=settings.redis_url, backend=settings.redis_url)
celery.conf.update(task_track_started=True, worker_prefetch_multiplier=1, task_time_limit=3600)


@celery.task(name="forge.execute")
def execute(job_id, lease=None):
    with Session() as s:
        if lease:
            from sqlalchemy import select
            from backend.app.models.v3 import SchedulerJob, GPUReservation
            import time

            metadata = s.scalar(
                select(SchedulerJob).where(SchedulerJob.job_id == job_id, SchedulerJob.lease == lease)
            )
            reservation = s.scalar(
                select(GPUReservation).where(
                    GPUReservation.lease == lease,
                    GPUReservation.state == "ACTIVE",
                    GPUReservation.expires_at > time.time(),
                )
            )
            if not metadata or not reservation or reservation.mode == "simulation":
                return
        claimed = s.execute(
            update(Job)
            .where(Job.id == job_id, Job.status == ("RESERVED" if lease else "QUEUED"))
            .values(status="RUNNING")
        )
        if claimed.rowcount != 1:
            s.rollback()
            return
        s.commit()
        job = s.get(Job, job_id)
        try:
            if job.kind in (
                "traffic_replay",
                "memory_analysis",
                "compression",
                "context_evaluation",
                "hybrid_inference",
                "source_analysis",
                "fault_lab",
                "experiment",
                "experiment_reproduce",
                "technical_report",
            ):
                from backend.app.services.v4_jobs import execute_v4

                result = execute_v4(job, s)
            elif job.kind in ("transformer_train", "attention_benchmark", "regression"):
                from backend.app.services.v3_jobs import execute_v3

                result = execute_v3(job, s)
            elif job.kind in ("optimization", "profiler"):
                from backend.app.services.advanced_jobs import execute_advanced

                result = execute_advanced(job, s)
            elif job.kind == "training":
                from llm.training.train import train

                ds = s.get(Dataset, job.config["dataset_id"])
                if not ds or ds.owner != job.owner:
                    raise ValueError("Dataset not found")
                result = train(job.config, ds.path, job.id)
            elif job.kind == "benchmark":
                from llm.serving.engine import engine

                if not engine.loaded_id:
                    engine.load(settings.model_id, settings.model_revision)
                result = asyncio.run(benchmark(job.config))
            elif job.kind == "evaluation":
                pairs = job.config.get("pairs", [])
                if not pairs:
                    result = {"status": "SKIPPED", "reason": "Ground truth required"}
                else:
                    result = {
                        "status": "VERIFIED",
                        "metrics": [quality(p["prediction"], p["reference"]) for p in pairs],
                    }
            else:
                raise ValueError("Unknown job kind")
            s.refresh(job)
            if job.status != "CANCELLED":
                job.result = result
                job.status = result.get("status", "COMPLETED")
                job.progress = 100
        except Exception as exc:
            s.refresh(job)
            if job.status != "CANCELLED":
                job.status = "FAILED"
                job.error = type(exc).__name__ + ": " + str(exc)[:300]
        if lease:
            from scheduler.resource_manager import release

            release(s, lease)
        s.commit()
        return json.dumps(job.result)
