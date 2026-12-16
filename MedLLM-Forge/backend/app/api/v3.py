from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from backend.app.security.auth import identity, admin
from backend.app.repositories.db import db
from backend.app.models.entities import Job
from backend.app.models.v3 import (
    CustomModelConfig,
    TransformerExperiment,
    AttentionBenchmark,
    GPUReservation,
    SchedulerJob,
)
from backend.app.services.job_queue import dispatch

router = APIRouter(prefix="/api/v3", tags=["V3"])


@router.get("/metrics")
def prometheus_metrics(user=Depends(identity), s=Depends(db)):
    from sqlalchemy import func

    admin(user)
    rows = s.execute(select(Job.status, func.count()).group_by(Job.status)).all()
    body = "# HELP forge_jobs Current persisted jobs by status\n# TYPE forge_jobs gauge\n"
    for status, count in rows:
        if status.isalnum() or status.replace("_", "").isalnum():
            body += f'forge_jobs{{status="{status}"}} {count}\n'
    return Response(body, media_type="text/plain; version=0.0.4")


class TrainInput(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=32)
    steps: int = Field(default=20, ge=1, le=200)


class AttentionInput(BaseModel):
    lengths: list[int] = Field(default=[128, 256], min_length=1, max_length=8)
    repeats: int = Field(default=3, ge=1, le=10)


class GenerateInput(BaseModel):
    prompt: str = Field(min_length=1, max_length=120)
    max_tokens: int = Field(default=16, ge=1, le=32)
    temperature: float = Field(default=0, ge=0, le=2)
    top_k: int = Field(default=20, ge=0, le=259)
    top_p: float = Field(default=0.9, gt=0, le=1)
    adapter_id: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")


@router.post("/transformer/{identifier}/generate")
async def generate_custom(identifier: str, payload: GenerateInput, user=Depends(identity), s=Depends(db)):
    from pathlib import Path
    import asyncio
    import re

    job = s.get(Job, identifier)
    if not job or job.owner != user["sub"] or job.kind != "transformer_train":
        raise HTTPException(404, "Training job not found")
    if job.status != "VERIFIED" or not re.fullmatch(r"[a-f0-9]{32}", identifier):
        raise HTTPException(409, "A verified local checkpoint is required")
    from llm.custom_model import ByteTokenizer

    tokens = ByteTokenizer().encode(payload.prompt)
    if len(tokens) + payload.max_tokens > 128:
        raise HTTPException(422, "Byte-token context limit exceeded")
    adapter = None
    if payload.adapter_id:
        from backend.app.models.v3 import AdapterVersion
        adapter = s.get(AdapterVersion, payload.adapter_id)
        if (not adapter or adapter.owner != user["sub"] or not adapter.active
                or adapter.manifest.get("base_job_id") != identifier):
            raise HTTPException(404, "Active compatible adapter not found")

    def execute():
        import torch
        from llm.custom_model.checkpoint import load_checkpoint
        from llm.custom_model.generation import generate

        model, state = load_checkpoint(Path("artifacts/custom_model") / identifier / "checkpoint.pt")
        model.eval()
        selected = model
        if adapter:
            from functools import partial
            from backend.app.api.adapters_v3 import request_registry
            registry = request_registry(model, adapter)
            selected = partial(registry.forward, adapter_id=adapter.id)
            selected.config = model.config
        ids = torch.tensor([tokens])
        with torch.inference_mode():
            attention = selected(ids, return_attention=True).attentions[0][0, 0].tolist()
            output = list(
                generate(
                    selected,
                    ids,
                    max_new_tokens=payload.max_tokens,
                    temperature=payload.temperature,
                    top_k=payload.top_k,
                    top_p=payload.top_p,
                )
            )
        return {
            "token_ids": output,
            "text": ByteTokenizer().decode(output),
            "input_token_ids": tokens,
            "first_layer_first_head_attention": attention,
            "training_steps": state["step"],
            "pretrained": False,
            "purpose": "educational",
            "checkpoint_job_id": identifier,
            "adapter_id": payload.adapter_id,
        }

    from backend.app.services.job_queue import local_capacity, local_executor

    if not local_capacity.acquire(blocking=False):
        raise HTTPException(429, "Local CPU execution capacity reached")
    future = local_executor.submit(execute)
    future.add_done_callback(lambda _: local_capacity.release())
    return await asyncio.wrap_future(future)


def serialize(row):
    return {c.name: getattr(row, c.name) for c in row.__table__.columns}


def dispatch_committed(session, job):
    session.commit()
    try:
        dispatch(job.id)
    except Exception:
        job.status, job.error = "BLOCKED", "Queue unavailable"
        session.commit()
    return serialize(job)


@router.get("/transformer/inspect")
def inspect_model(preset: str = "tiny", user=Depends(identity)):
    from llm.custom_model import ModelConfig, MiniTransformer

    try:
        config = ModelConfig.preset(preset)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    # Meta tensors count real architecture parameters without allocating Medium weights.
    import torch

    with torch.device("meta"):
        model = MiniTransformer(config)
    return model.inspect()


@router.post("/transformer/train", status_code=202)
def train(payload: TrainInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    from llm.custom_model import ModelConfig, ByteTokenizer

    if any(len(ByteTokenizer().encode(text, eos=True)) > 128 for text in payload.texts):
        raise HTTPException(422, "Split training text into rows of at most 128 byte tokens")
    config = CustomModelConfig(
        owner=user["sub"], mode="educational", name="tiny", config=ModelConfig().to_dict()
    )
    job = Job(owner=user["sub"], kind="transformer_train", config=payload.model_dump())
    s.add_all([config, job])
    s.flush()
    s.add(TransformerExperiment(owner=user["sub"], mode="measured_cpu", job_id=job.id, config_id=config.id))
    return dispatch_committed(s, job)


@router.post("/attention/benchmark", status_code=202)
def attention(payload: AttentionInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    if any(n < 1 or n > 4096 for n in payload.lengths):
        raise HTTPException(422, "Sequence lengths must be 1..4096")
    job = Job(owner=user["sub"], kind="attention_benchmark", config=payload.model_dump())
    s.add(job)
    s.flush()
    s.add(AttentionBenchmark(owner=user["sub"], mode="measured_cpu", job_id=job.id))
    return dispatch_committed(s, job)


@router.get("/experiments")
def experiments(user=Depends(identity), s=Depends(db)):
    return [
        serialize(row)
        for row in s.scalars(
            select(Job)
            .where(Job.owner == user["sub"], Job.kind.in_(["transformer_train", "attention_benchmark"]))
            .order_by(Job.created_at.desc())
            .limit(100)
        )
    ]


@router.get("/scheduler/status")
def scheduler_status(user=Depends(identity), s=Depends(db)):
    admin(user)
    return {
        "resources": [
            serialize(r) for r in s.scalars(select(GPUReservation).where(GPUReservation.kind == "RESOURCE"))
        ],
        "transport": "existing jobs/Celery",
        "gpu_execution_verified": False,
    }


@router.get("/scheduler/jobs")
def scheduler_jobs(user=Depends(identity), s=Depends(db)):
    return [
        serialize(r)
        for r in s.scalars(
            select(SchedulerJob).join(Job, Job.id == SchedulerJob.job_id).where(Job.owner == user["sub"])
        )
    ]


class ResourceInput(BaseModel):
    gpu_id: str = Field(pattern=r"^virtual:[a-zA-Z0-9_-]{1,48}$")
    total_bytes: int = Field(gt=0, le=1024 ** 4)


@router.post("/scheduler/resources", status_code=201)
def virtual_resource(payload: ResourceInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    from scheduler.resource_manager import register_resource
    try:
        row = register_resource(s, payload.gpu_id, payload.total_bytes, mode="simulation")
        s.commit()
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None
    return serialize(row)


class ScheduledInput(BaseModel):
    memory_bytes: int = Field(gt=0, le=1024 ** 4)
    priority: int = Field(default=0, ge=-100, le=100)


@router.post("/scheduler/simulated-jobs", status_code=201)
def simulated_job(payload: ScheduledInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    from scheduler.job_queue import enqueue
    job = enqueue(s, user["sub"], "evaluation", {"pairs": [], "simulation": True},
                  payload.memory_bytes, payload.priority)
    s.commit()
    return serialize(job)


class AcquireInput(BaseModel):
    gpu_id: str = Field(pattern=r"^virtual:[a-zA-Z0-9_-]{1,48}$")
    policy: str = "priority"


@router.post("/scheduler/simulate-acquire")
def simulated_acquire(payload: AcquireInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    from scheduler.scheduler import acquire
    try:
        result = acquire(s, payload.gpu_id, "simulation-operator", policy=payload.policy)
        s.commit()
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    return {"mode": "simulation", "reservation": result, "execution_performed": False}
