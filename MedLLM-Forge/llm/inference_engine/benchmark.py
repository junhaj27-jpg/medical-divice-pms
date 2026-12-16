import asyncio
import statistics
import time
import hashlib
from .engine import CustomInferenceEngine
from .request import GenerationOptions


async def benchmark(repeats=5, concurrency=2, checkpoint=None):
    if not 3 <= repeats <= 30 or not 1 <= concurrency <= 8:
        raise ValueError("Use 3..30 repeats and 1..8 concurrent requests for local CPU smoke")
    engine = CustomInferenceEngine(max_active=concurrency, max_batch_size=concurrency)
    await engine.load_model(checkpoint)
    options = GenerationOptions(max_new_tokens=8)
    prompt = "Synthetic CAPA review:"
    samples = []
    try:
        await engine.generate("synthetic-warmup", prompt, options)
        for _ in range(repeats):
            start = time.perf_counter()
            rows = await asyncio.gather(
                *(engine.generate(f"synthetic-{i}", prompt, options) for i in range(concurrency))
            )
            elapsed = time.perf_counter() - start
            samples.append(
                {
                    "wall_s": elapsed,
                    "latency_s": [row["elapsed_s"] for row in rows],
                    "ttft_s": [row["tokens"][0]["elapsed_s"] for row in rows],
                    "output_tokens": sum(row["output_tokens"] for row in rows),
                    "errors": sum(row["state"] != "COMPLETED" for row in rows),
                }
            )
        latencies = sorted(value for sample in samples for value in sample["latency_s"])
        import math

        return {
            "status": "VERIFIED",
            "mode": "measured_cpu",
            "backend": "custom",
            "model_revision": engine.model_revision,
            "concurrency": concurrency,
            "repeats": repeats,
            "input_tokens": len(engine.tokenizer.encode(prompt)),
            "input_length": len(engine.tokenizer.encode(prompt)),
            "dataset_hash": hashlib.sha256(prompt.encode()).hexdigest(),
            "tokenizer_revision": "utf8-byte-v1",
            "precision": "fp32",
            "generation_config": vars(options),
            "latency_samples_s": latencies,
            "error_rate": sum(row["errors"] for row in samples) / (repeats * concurrency),
            "memory_bytes": None,
            "quality": None,
            "samples": samples,
            "p95_s": latencies[math.ceil(0.95 * len(latencies)) - 1],
            "mean_s": statistics.mean(latencies),
            "tokens_per_second": sum(r["output_tokens"] for r in samples) / sum(r["wall_s"] for r in samples),
            "kv_bytes_after": engine.cache.bytes,
            "pretrained": False,
            "quality_scope": "not measured; educational random or explicitly supplied Tiny checkpoint",
        }
    finally:
        await engine.unload_model()
