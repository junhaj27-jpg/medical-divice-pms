import time
from pydantic import BaseModel, Field


class DistributedPlan(BaseModel):
    strategy: str = "ddp"
    world_size: int = Field(default=2, ge=1, le=64)
    gpu_ids: list[int] = Field(default_factory=list)
    checkpoint: str | None = None


def validate_plan(plan, hardware):
    reasons = []
    if plan.strategy not in (
        "ddp",
        "fsdp",
        "deepspeed",
        "accelerate",
        "ray",
        "tensor_parallel",
        "pipeline_parallel",
    ):
        reasons.append("Unsupported strategy")
    if plan.world_size < 2:
        reasons.append("Multi-GPU requires at least two devices")
    if len(set(plan.gpu_ids)) != len(plan.gpu_ids) or len(plan.gpu_ids) != plan.world_size:
        reasons.append("GPU assignment mismatch")
    available = {d["index"] for d in hardware["devices"]}
    if not set(plan.gpu_ids) <= available:
        reasons.append("Assigned GPU unavailable")
    return {
        "status": "SKIPPED" if reasons else "IMPLEMENTED",
        "valid": not reasons,
        "reasons": reasons,
        "executed": False,
    }


def worker_health(last_heartbeat_s, now_s=None, ttl_s=30):
    return "FAILED" if (time.time() if now_s is None else now_s) - last_heartbeat_s > ttl_s else "HEALTHY"


def scaling(single_s, multi_s, world_size):
    if min(single_s, multi_s) <= 0 or world_size < 2:
        raise ValueError("Actual single/multi measurements and at least 2 GPUs required")
    speedup = single_s / multi_s
    return {
        "speedup": speedup,
        "scaling_efficiency": speedup / world_size,
        "communication_overhead_s": None,
        "mode": "measured_ratio",
    }
