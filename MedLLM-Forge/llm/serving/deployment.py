from pydantic import BaseModel, Field


class DeploymentLimits(BaseModel):
    max_error_rate: float = Field(default=0.01, ge=0, le=1)
    max_latency_s: float = Field(default=5, gt=0)
    min_quality: float = Field(default=0.8, ge=0, le=1)
    min_samples: int = Field(default=30, ge=1)
    max_memory_bytes: int = Field(default=8_000_000_000, gt=0)
    canary_ratio: float = Field(default=0.05, gt=0, lt=1)
    observation_seconds: int = Field(default=60, ge=1)


def validate_deployment(limits, measurements, available_bytes, old_bytes, new_bytes):
    reasons = []
    required = [
        "integrity_verified",
        "healthy",
        "warmed",
        "quality",
        "samples",
        "error_rate",
        "latency_s",
        "memory_bytes",
        "observed_seconds",
    ]
    if any(k not in measurements for k in required):
        return {
            "valid": False,
            "status": "BLOCKED",
            "reasons": ["Missing actual measurements"],
            "zero_downtime_possible": available_bytes >= old_bytes + new_bytes,
        }
    if not all(measurements.get(k) is True for k in ["integrity_verified", "healthy", "warmed"]):
        reasons.append("Integrity/health/warmup gate failed")
    checks = [
        ("quality", lambda n: n >= limits.min_quality),
        ("samples", lambda n: n >= limits.min_samples),
        ("error_rate", lambda n: n <= limits.max_error_rate),
        ("latency_s", lambda n: n <= limits.max_latency_s),
        ("memory_bytes", lambda n: n <= limits.max_memory_bytes),
        ("observed_seconds", lambda n: n >= limits.observation_seconds),
    ]
    for key, fn in checks:
        if not isinstance(measurements[key], (int, float)) or not fn(measurements[key]):
            reasons.append(key + " gate failed")
    enough = available_bytes >= old_bytes + new_bytes
    if not enough:
        reasons.append("Insufficient memory for two replicas; zero downtime unavailable")
    return {
        "valid": not reasons,
        "status": "VERIFIED" if not reasons else "BLOCKED",
        "reasons": reasons,
        "zero_downtime_possible": enough,
        "execution": "validation_only",
        "production_approval_required": True,
    }


def next_state(current, event):
    transitions = {
        ("DRAFT", "validate"): "VALIDATED",
        ("VALIDATED", "observe"): "OBSERVING",
        ("OBSERVING", "promote"): "ACTIVE",
        ("OBSERVING", "breach"): "ROLLED_BACK",
        ("ACTIVE", "breach"): "ROLLED_BACK",
        ("ACTIVE", "rollback"): "ROLLED_BACK",
    }
    if (current, event) not in transitions:
        raise ValueError("Invalid deployment transition")
    return transitions[(current, event)]


def select_revision(strategy, old, new, bucket, ratio=0.05):
    if strategy not in ("blue_green", "canary", "shadow", "ab") or not 0 <= bucket < 1 or not 0 < ratio < 1:
        raise ValueError("Invalid traffic strategy")
    if strategy == "shadow":
        return {"primary": old, "shadow": new, "side_effects_allowed": False}
    if strategy == "blue_green":
        return {"primary": new, "shadow": None}
    return {"primary": new if bucket < (0.5 if strategy == "ab" else ratio) else old, "shadow": None}
