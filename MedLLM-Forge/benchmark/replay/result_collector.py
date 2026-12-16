import math
import statistics


def summarize(rows, elapsed):
    successful = [r for r in rows if r["status"] == "COMPLETED"]
    latencies = sorted(r["latency_s"] for r in successful)
    return {
        "requests": len(rows),
        "completed": len(successful),
        "failed": sum(r["status"] in {"FAILED", "TIMEOUT", "CANCELLED"} for r in rows),
        "skipped": sum(r["status"] == "SKIPPED" for r in rows),
        "aborted": sum(r["status"] == "ABORTED" for r in rows),
        "p95_s": latencies[math.ceil(0.95 * len(latencies)) - 1] if latencies else None,
        "mean_s": statistics.mean(latencies) if latencies else None,
        "requests_per_second": len(successful) / elapsed if elapsed > 0 else None,
        "output_tokens_per_second": sum(r.get("output_tokens", 0) for r in successful) / elapsed
        if elapsed > 0
        else None,
        "elapsed_s": elapsed,
    }
