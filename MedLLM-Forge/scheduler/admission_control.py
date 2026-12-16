import math


def validate(memory_bytes, estimated_seconds, max_retries, priority, deadline=None):
    if (
        memory_bytes <= 0
        or not math.isfinite(estimated_seconds)
        or estimated_seconds <= 0
        or not 0 <= max_retries <= 5
        or not -100 <= priority <= 100
        or (deadline is not None and not math.isfinite(deadline))
    ):
        raise ValueError("Invalid scheduler admission limits")
