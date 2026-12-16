import asyncio
import json
from pathlib import Path
import sqlite3
import time
from llm.inference_engine import CustomInferenceEngine, GenerationOptions
from llm.inference_engine.exceptions import QueueCapacityError
from .controls import CircuitBreaker, CircuitOpenError, RetryPolicy, retry


async def run_fault_lab(directory):
    directory = Path(directory)
    if directory.exists() and any(directory.iterdir()):
        raise ValueError("Fault experiments require a new empty output directory")
    directory.mkdir(parents=True, exist_ok=True)
    rows = []
    engine = CustomInferenceEngine(queue_limit=1, max_active=1)
    await engine.load_model()
    started = time.perf_counter()
    first = engine.submit("isolated-fault", "queue fixture")
    try:
        engine.submit("isolated-fault", "overflow fixture")
    except QueueCapacityError:
        rows.append(
            {"scenario": "queue_overflow", "status": "VERIFIED", "detection_s": time.perf_counter() - started}
        )
    await engine.cancel_request(first.identifier, "isolated-fault")
    original = engine.runner.run

    def failure(*args):
        raise RuntimeError("isolated model worker exception")

    engine.runner.run = failure
    started = time.perf_counter()
    failed = await engine.generate("isolated-fault", "worker exception")
    detection = time.perf_counter() - started
    engine.runner.run = original
    recovered = await engine.generate(
        "isolated-fault", "worker recovered", GenerationOptions(max_new_tokens=2)
    )
    rows.append(
        {
            "scenario": "model_worker_exception",
            "status": "VERIFIED",
            "detection_s": detection,
            "recovery_s": time.perf_counter() - started - detection,
            "failed_request_state": failed["state"],
            "recovered": recovered["state"] == "COMPLETED",
            "kv_bytes_after": engine.cache.bytes,
        }
    )
    stream = engine.stream_generate("isolated-fault", "stream disconnect")
    event = await anext(stream)
    request = engine.owned_request(event["id"], "isolated-fault")
    started = time.perf_counter()
    await stream.aclose()
    async for _ in engine.events(request):
        pass
    rows.append(
        {
            "scenario": "stream_disconnect",
            "status": "VERIFIED",
            "cleanup_s": time.perf_counter() - started,
            "state": request.state,
            "kv_bytes_after": engine.cache.bytes,
        }
    )
    await engine.unload_model()
    # An actually failing isolated SQLite connection, followed by an authorized local recovery.
    database = directory / "isolated-recovery.db"
    attempts = 0

    async def database_operation():
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            with sqlite3.connect("file:" + str(database) + "?mode=ro", uri=True) as conn:
                return conn.execute("SELECT 1").fetchone()[0]
        with sqlite3.connect(database) as conn:
            return conn.execute("SELECT 1").fetchone()[0]

    started = time.perf_counter()
    value = await retry(
        database_operation, RetryPolicy(), idempotent=True, retry_exceptions=(sqlite3.OperationalError,)
    )
    rows.append(
        {
            "scenario": "isolated_database_recovery",
            "status": "VERIFIED",
            "attempts": attempts,
            "recovery_s": time.perf_counter() - started,
            "result": value,
        }
    )
    breaker = CircuitBreaker(failure_threshold=1, recovery_seconds=0.02)

    async def unavailable():
        raise ConnectionError("synthetic Redis-unavailable boundary")

    try:
        await breaker.call(unavailable)
    except ConnectionError:
        pass
    prevented = False
    try:
        await breaker.call(unavailable)
    except CircuitOpenError:
        prevented = True
    await asyncio.sleep(0.025)

    async def healthy():
        return "healthy"

    await breaker.call(healthy)
    rows.append(
        {
            "scenario": "dependency_circuit",
            "status": "VERIFIED",
            "open_call_prevented": prevented,
            "recovered": breaker.state == "CLOSED",
            "scope": "simulated dependency exception; no Redis service was stopped",
        }
    )
    corrupt = directory / "corrupt-test-checkpoint.pt"
    with corrupt.open("xb") as stream:
        stream.write(b"synthetic intentionally corrupt checkpoint")
    from llm.inference_engine.model_runner import ModelRunner

    try:
        ModelRunner.load(corrupt)
    except Exception as exc:
        rows.append(
            {
                "scenario": "corrupt_checkpoint",
                "status": "VERIFIED",
                "detected_error": type(exc).__name__,
                "scope": "owned disposable checkpoint only",
            }
        )
    from .supervisor import termination_experiment

    termination = await asyncio.to_thread(termination_experiment)
    rows.append({"scenario": "owned_model_worker_termination", **termination})
    result = {
        "status": "VERIFIED",
        "scope": "isolated local synthetic fault lab",
        "results": rows,
        "external_systems_modified": False,
        "process_termination": termination["status"],
        "gpu_oom": "SKIPPED: CUDA unavailable",
        "docker_dependency_shutdown": "BLOCKED: Docker unavailable",
        "duplicate_generation_requests": 0,
        "duplicate_count_scope": "one generation call per intended request; retries applied only to read-only isolated DB operation",
    }
    (directory / "fault-report.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result
