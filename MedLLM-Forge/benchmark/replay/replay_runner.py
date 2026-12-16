import asyncio
import time
from .load_controller import LEVELS, delay, resources_exceeded
from .request_recorder import record_metadata
from .result_collector import summarize


async def run_replay(
    workload,
    engine,
    concurrency=1,
    pattern="constant",
    rag=None,
    tool=None,
    resource_check=resources_exceeded,
):
    from llm.inference_engine import GenerationOptions

    if concurrency not in LEVELS or not 1 <= len(workload) <= 1000:
        raise ValueError("Bounded workload and allowed concurrency level required")
    if pattern not in {"constant", "ramp", "burst", "mixed", "long_running", "recovery"}:
        raise ValueError("Unknown load pattern")
    # Validate all inputs before issuing any work.
    metadata = [record_metadata(row) for row in workload]
    semaphore = asyncio.Semaphore(concurrency)
    aborted = asyncio.Event()
    start = time.perf_counter()

    async def one(index, request):
        await delay(pattern, index, len(workload))
        async with semaphore:
            reasons = resource_check()
            if reasons or aborted.is_set():
                aborted.set()
                return {**metadata[index], "status": "ABORTED", "reason": reasons or ["Resource stop active"]}
            begun = time.perf_counter()
            try:
                if request["scenario"] == "D":
                    if rag is None:
                        return {
                            **metadata[index],
                            "status": "SKIPPED",
                            "reason": "No owned RAG callback configured",
                        }
                    value = await rag(request)
                elif request["scenario"] == "E":
                    if tool is None:
                        return {
                            **metadata[index],
                            "status": "SKIPPED",
                            "reason": "No authorized read-only tool callback configured",
                        }
                    value = await tool(request)
                else:
                    value = await engine.generate(
                        "synthetic-replay",
                        request["prompt"],
                        GenerationOptions(max_new_tokens=request["max_new_tokens"], timeout_seconds=30),
                    )
                return {
                    **metadata[index],
                    "status": value.get("state", "COMPLETED"),
                    "completed_at_s": time.perf_counter() - start,
                    "latency_s": time.perf_counter() - begun,
                    "output_tokens": value.get("output_tokens", 0),
                    "ttft_s": value.get("tokens", [{}])[0].get("elapsed_s") if value.get("tokens") else None,
                }
            except Exception as exc:
                return {
                    **metadata[index],
                    "status": "FAILED",
                    "error": type(exc).__name__,
                    "latency_s": time.perf_counter() - begun,
                }

    async def watch_resources():
        while True:
            await asyncio.sleep(0.05)
            if resource_check():
                aborted.set()
                for request in list(engine.sequences.requests.values()):
                    if request.owner == "synthetic-replay" and request.state not in {
                        "COMPLETED",
                        "CANCELLED",
                        "FAILED",
                        "TIMEOUT",
                    }:
                        await engine.cancel_request(request.identifier, request.owner)
                return

    watcher = asyncio.create_task(watch_resources())
    try:
        rows = await asyncio.gather(*(one(i, row) for i, row in enumerate(workload)))
    finally:
        watcher.cancel()
        try:
            await watcher
        except asyncio.CancelledError:
            pass
    return {
        "status": "ABORTED" if aborted.is_set() else "PARTIAL" if any(row["status"] != "COMPLETED" for row in rows) else "VERIFIED",
        "mode": "measured_synthetic_local",
        "concurrency": concurrency,
        "pattern": pattern,
        "results": rows,
        "summary": summarize(rows, time.perf_counter() - start),
        "raw_user_text_recorded": False,
        "target": "in-process owned custom engine",
    }
