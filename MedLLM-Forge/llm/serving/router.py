from typing import Literal
from pydantic import BaseModel, Field
import math
from backend.app.services.tracing import traced


class Candidate(BaseModel):
    model_id: str
    local: bool = True
    allowed_owners: list[str] = Field(default_factory=list)
    ready: bool = True
    quality: float | None = Field(default=None, ge=0, le=1)
    latency_s: float | None = Field(default=None, ge=0)
    cost: float | None = Field(default=None, ge=0)
    free_memory_bytes: int = Field(default=0, ge=0)
    required_memory_bytes: int = Field(default=0, ge=0)
    queue: int = Field(default=0, ge=0)
    context_limit: int = Field(default=4096, ge=1)
    tasks: list[str] = Field(default_factory=lambda: ["chat"])


class RoutingRequest(BaseModel):
    policy: Literal[
        "Fastest", "Highest Quality", "Lowest Cost", "Balanced", "Local Only", "Custom Policy"
    ] = "Balanced"
    input_tokens: int = Field(default=128, ge=1)
    output_tokens: int = Field(default=128, ge=1)
    task: str = "chat"
    min_quality: float = Field(default=0, ge=0, le=1)
    sensitive: bool = True
    weights: dict[str, float] = Field(default_factory=lambda: {"quality": 0.5, "latency": 0.3, "cost": 0.2})


@traced("model.router")
def route(candidates, request, owner, failed_ids=()):
    eligible = []
    excluded = {}
    for c in candidates:
        reasons = []
        if not c.local:
            reasons.append("External routing disabled; explicit transport approval workflow required")
        if c.allowed_owners and owner not in c.allowed_owners:
            reasons.append("Access denied")
        if not c.ready or c.model_id in failed_ids:
            reasons.append("Model unhealthy")
        if c.context_limit < request.input_tokens + request.output_tokens:
            reasons.append("Context capacity")
        if c.required_memory_bytes > c.free_memory_bytes:
            reasons.append("Insufficient memory")
        if request.task not in c.tasks:
            reasons.append("Task capability mismatch")
        if request.min_quality and (c.quality is None or c.quality < request.min_quality):
            reasons.append("Quality floor not verified")
        if reasons:
            excluded[c.model_id] = reasons
        else:
            eligible.append(c)
    if not eligible:
        return {
            "status": "BLOCKED",
            "selected": None,
            "excluded": excluded,
            "reason": "No authorized healthy local candidate satisfies constraints",
        }
    policy = request.policy
    if policy == "Fastest":
        eligible = [c for c in eligible if c.latency_s is not None]

        def key(c):
            return c.latency_s * (1 + c.queue)
    elif policy == "Highest Quality":
        eligible = [c for c in eligible if c.quality is not None]

        def key(c):
            return -c.quality
    elif policy == "Lowest Cost":
        eligible = [c for c in eligible if c.cost is not None]

        def key(c):
            return c.cost
    else:
        eligible = [
            c for c in eligible if c.quality is not None and c.latency_s is not None and c.cost is not None
        ]
        weights = request.weights
        if (
            any(
                k not in {"quality", "latency", "cost"} or not math.isfinite(v) or v < 0
                for k, v in weights.items()
            )
            or sum(weights.values()) <= 0
        ):
            raise ValueError("Invalid custom weights")

        def key(c):
            quality = 1 - c.quality
            latency = c.latency_s * (1 + c.queue) / (1 + c.latency_s * (1 + c.queue))
            cost = c.cost / (1 + c.cost)
            return (
                weights.get("quality", 0) * quality
                + weights.get("latency", 0) * latency
                + weights.get("cost", 0) * cost
            )

    if not eligible:
        return {
            "status": "BLOCKED",
            "selected": None,
            "excluded": excluded,
            "reason": "Policy requires measured quality/latency or user-specified cost",
        }
    selected = min(eligible, key=key)
    return {
        "status": "VERIFIED",
        "selected": selected.model_id,
        "fallback_order": [c.model_id for c in sorted(eligible, key=key)],
        "excluded": excluded,
        "reason": policy + " policy after ACL, health, context, memory and quality filtering",
        "decision_only": True,
    }
