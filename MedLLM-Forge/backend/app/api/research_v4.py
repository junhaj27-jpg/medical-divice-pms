from typing import Literal
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select
from backend.app.security.auth import identity, admin
from backend.app.repositories.db import db
from backend.app.models.entities import Job
from backend.app.models.v4 import ReplayWorkload, ReplayRun, CompressionExperiment, ContextExperiment
from backend.app.api.v3 import dispatch_committed

router = APIRouter(prefix="/api/v1", tags=["V4 research jobs"])


class ReplayInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    count: int = Field(default=6, ge=1, le=100)
    concurrency: Literal[1, 2, 5, 10, 20, 30, 50] = 1
    pattern: Literal["constant", "ramp", "burst", "mixed", "long_running", "recovery"] = "constant"
    scenarios: list[Literal["A", "B", "C", "D", "E", "F"]] = Field(
        default=["A", "F"], min_length=1, max_length=6
    )


@router.post("/replay/run", status_code=202)
def replay(payload: ReplayInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    workload = ReplayWorkload(
        owner=user["sub"], name="synthetic replay", config=payload.model_dump(), mode="synthetic"
    )
    job = Job(owner=user["sub"], kind="traffic_replay", config=payload.model_dump())
    s.add_all([workload, job])
    s.flush()
    s.add(ReplayRun(owner=user["sub"], workload_id=workload.id, job_id=job.id, mode="measured_synthetic"))
    return dispatch_committed(s, job)


def owned_jobs(session, user, kind):
    return [
        {"id": r.id, "status": r.status, "result": r.result, "error": r.error}
        for r in session.scalars(
            select(Job)
            .where(Job.owner == user["sub"], Job.kind == kind)
            .order_by(Job.created_at.desc())
            .limit(100)
        )
    ]


@router.get("/replay/results")
def replay_results(user=Depends(identity), s=Depends(db)):
    return owned_jobs(s, user, "traffic_replay")


class MemoryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    repeats: int = Field(default=10, ge=10, le=30)
    scenario: Literal["load_unload", "inference", "cancel", "timeout", "exception"] = "load_unload"


@router.post("/memory/analyze", status_code=202)
def memory(payload: MemoryInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    job = Job(owner=user["sub"], kind="memory_analysis", config=payload.model_dump())
    s.add(job)
    s.flush()
    return dispatch_committed(s, job)


@router.get("/memory/history")
def memory_history(user=Depends(identity), s=Depends(db)):
    return owned_jobs(s, user, "memory_analysis")


class CompressionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    method: Literal["magnitude", "structured", "fp32", "fp16", "bf16", "int8", "int4", "dynamic_int8"] = (
        "magnitude"
    )
    ratios: list[float] = Field(default=[0, 0.1, 0.2, 0.3, 0.4, 0.5], min_length=1, max_length=6)


@router.post("/compression/run", status_code=202)
def compress(payload: CompressionInput, user=Depends(identity), s=Depends(db)):
    from fastapi import HTTPException
    import math

    admin(user)
    if any(not math.isfinite(value) or not 0 <= value <= 0.5 for value in payload.ratios):
        raise HTTPException(422, "Pruning ratios must be finite values 0..0.5")
    job = Job(owner=user["sub"], kind="compression", config=payload.model_dump())
    s.add(job)
    s.flush()
    s.add(
        CompressionExperiment(
            owner=user["sub"], job_id=job.id, config=payload.model_dump(), mode="measured_cpu"
        )
    )
    return dispatch_committed(s, job)


@router.get("/compression/results")
def compression_results(user=Depends(identity), s=Depends(db)):
    return owned_jobs(s, user, "compression")


class ContextInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lengths: list[Literal[512, 1024, 2048, 4096, 8192, 16384, 32768]] = Field(
        default=[512], min_length=1, max_length=7
    )
    methods: list[Literal["full", "sliding", "chunked", "hierarchical", "rag"]] = Field(
        default=["full", "rag"], min_length=1, max_length=5
    )
    max_chunks: int = Field(default=16, ge=1, le=128)


@router.post("/context/evaluate", status_code=202)
def context(payload: ContextInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    job = Job(owner=user["sub"], kind="context_evaluation", config=payload.model_dump())
    s.add(job)
    s.flush()
    s.add(
        ContextExperiment(owner=user["sub"], job_id=job.id, config=payload.model_dump(), mode="synthetic_cpu")
    )
    return dispatch_committed(s, job)


class HybridInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["cpu", "gpu", "layer_map", "weight_offload"] = "cpu"
    ram_budget_bytes: int = Field(default=1024 ** 3, ge=1, le=4 * 1024 ** 3)
    gpu_budget_bytes: int = Field(default=64 * 1024 ** 2, ge=1, le=4 * 1024 ** 3)
    block_devices: dict[int, str] = Field(default_factory=dict, max_length=2)


@router.post("/hybrid/evaluate", status_code=202)
def hybrid(payload: HybridInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    job = Job(owner=user["sub"], kind="hybrid_inference", config=payload.model_dump())
    s.add(job)
    s.flush()
    return dispatch_committed(s, job)
