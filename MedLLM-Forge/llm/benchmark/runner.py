import asyncio
import json
import platform
import statistics
import time
import importlib.metadata
from llm.serving.engine import engine
from backend.app.schemas.contracts import Generation, Message


def percentile(values, p):
    if not values:
        return None
    ordered = sorted(values)
    i = (len(ordered) - 1) * p / 100
    low = int(i)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (i - low)


async def benchmark(config):
    concurrency = int(config.get("concurrency", 1))
    repeats = int(config.get("repeats", 3))
    if concurrency not in [1, 5, 10, 20, 50] or not 1 <= repeats <= 10:
        raise ValueError("Invalid benchmark size")
    if not engine.loaded_id:
        return {"status": "SKIPPED", "reason": "No model loaded"}
    if concurrency > 1 and engine.model is not None:
        return {"status": "SKIPPED", "reason": "CPU engine supports one active generation"}
    request = Generation(
        model=engine.loaded_id,
        messages=[
            Message(role="user", content=config.get("prompt", "Classify: CAPA effectiveness check missing."))
        ],
        max_tokens=min(int(config.get("max_tokens", 32)), 512),
        temperature=0,
    )

    async def one():
        start = time.perf_counter()
        arrivals = []
        content = ""
        async for event in engine.stream(request):
            if event == "[DONE]":
                continue
            text = json.loads(event)["choices"][0].get("delta", {}).get("content", "")
            if text:
                arrivals.append(time.perf_counter() - start)
                content += text
        # Stream chunks are NOT tokens. ITL/TPOT require token timestamps, unavailable here.
        return {
            "latency_s": time.perf_counter() - start,
            "ttft_s": arrivals[0] if arrivals else None,
            "output": content,
            "output_tokens": len(engine.tokenizer.encode(content, add_special_tokens=False))
            if engine.tokenizer
            else None,
        }

    await one()  # warmup excluded
    start = time.perf_counter()
    samples = []
    errors = 0
    for _ in range(repeats):
        batch = await asyncio.gather(*(one() for _ in range(concurrency)), return_exceptions=True)
        for item in batch:
            if isinstance(item, Exception):
                errors += 1
            else:
                samples.append(item)
    elapsed = time.perf_counter() - start
    latencies = [x["latency_s"] for x in samples]
    versions = {p: importlib.metadata.version(p) for p in ["fastapi", "httpx"]}
    return {
        "status": "VERIFIED",
        "samples": samples,
        "errors": errors,
        "error_rate": errors / (repeats * concurrency),
        "p50_s": percentile(latencies, 50),
        "p90_s": percentile(latencies, 90),
        "p95_s": percentile(latencies, 95),
        "p99_s": percentile(latencies, 99),
        "mean_s": statistics.mean(latencies) if latencies else None,
        "variance_s2": statistics.variance(latencies) if len(latencies) > 1 else None,
        "requests_per_second": len(samples) / elapsed,
        "tokens_per_second": sum(s["output_tokens"] for s in samples) / elapsed
        if all(s["output_tokens"] is not None for s in samples)
        else None,
        "itl_s": None,
        "tpot_s": None,
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "versions": versions,
        },
        "config": config,
        "warmup_requests": 1,
    }
