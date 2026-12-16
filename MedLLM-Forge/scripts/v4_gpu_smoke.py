import asyncio
import json
from pathlib import Path
import torch
from llm.hybrid.lab import evaluate_hybrid


def main():
    if not torch.cuda.is_available():
        raise RuntimeError("GPU runner unavailable; do not report GPU verification")
    torch.cuda.reset_peak_memory_stats()
    result = asyncio.run(evaluate_hybrid("gpu"))
    if result["status"] != "VERIFIED":
        raise RuntimeError(result.get("reason", "GPU smoke did not complete"))
    result["peak_allocated_bytes"] = torch.cuda.max_memory_allocated()
    result["peak_reserved_bytes"] = torch.cuda.max_memory_reserved()
    path = Path("artifacts/v4/gpu-smoke.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
