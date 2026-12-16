import asyncio
from dataclasses import dataclass
import math
import random
import time


class CircuitOpenError(RuntimeError):
    pass


@dataclass(frozen=True)
class RetryPolicy:
    attempts: int = 3
    initial_delay: float = 0.02
    maximum_delay: float = 0.2


async def retry(
    operation, policy=None, idempotent=False, retry_exceptions=(ConnectionError, TimeoutError), seed=7
):
    policy = policy or RetryPolicy()
    if not idempotent:
        return await operation()
    if (
        not 1 <= policy.attempts <= 5
        or not 0 <= policy.initial_delay <= policy.maximum_delay <= 5
        or not math.isfinite(policy.maximum_delay)
    ):
        raise ValueError("Bounded finite retry policy required")
    rng = random.Random(seed)
    for attempt in range(policy.attempts):
        try:
            return await operation()
        except retry_exceptions:
            if attempt + 1 == policy.attempts:
                raise
            delay = min(policy.maximum_delay, policy.initial_delay * 2**attempt)
            await asyncio.sleep(delay * (0.9 + 0.2 * rng.random()))


class CircuitBreaker:
    def __init__(self, failure_threshold=3, recovery_seconds=1, clock=time.monotonic):
        if not 1 <= failure_threshold <= 100 or not math.isfinite(recovery_seconds) or recovery_seconds <= 0:
            raise ValueError("Positive bounded circuit settings required")
        self.threshold, self.recovery_seconds, self.clock = failure_threshold, recovery_seconds, clock
        self.failures, self.opened, self.state = 0, None, "CLOSED"
        self.lock = asyncio.Lock()

    async def call(self, operation):
        async with self.lock:
            if self.state == "HALF_OPEN":
                raise CircuitOpenError("Recovery probe already active")
            if self.state == "OPEN":
                if self.clock() - self.opened < self.recovery_seconds:
                    raise CircuitOpenError("Dependency circuit open; wait for recovery probe")
                self.state = "HALF_OPEN"
        try:
            result = await operation()
        except BaseException:
            async with self.lock:
                self.failures += 1
                if self.failures >= self.threshold or self.state == "HALF_OPEN":
                    self.state, self.opened = "OPEN", self.clock()
            raise
        async with self.lock:
            self.failures, self.opened, self.state = 0, None, "CLOSED"
        return result


def dead_letter(session, job_id, owner, error_type):
    from backend.app.models.entities import Job

    job = session.get(Job, job_id)
    if not job or job.owner != owner:
        raise ValueError("Job not found")
    if job.status == "DEAD_LETTER":
        return False
    if job.status not in {"FAILED", "BLOCKED"}:
        raise ValueError("Only failed or blocked jobs may enter the dead-letter state")
    job.status, job.error = "DEAD_LETTER", error_type[:128]
    session.flush()
    return True


async def fallback(primary, secondary, retryable=(ConnectionError, TimeoutError)):
    """Caller supplies two equally authorized local operations; no implicit external fallback."""
    try:
        return {"used_fallback": False, "result": await primary()}
    except retryable:
        return {"used_fallback": True, "result": await secondary()}
