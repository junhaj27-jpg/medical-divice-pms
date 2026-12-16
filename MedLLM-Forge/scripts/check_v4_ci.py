import asyncio
import json
import os
from pathlib import Path
import torch
from llm.inference_engine.benchmark import benchmark


def main():
    torch.set_num_threads(1)
    result = asyncio.run(benchmark(repeats=3, concurrency=2))
    assert result["error_rate"] == 0
    assert result["kv_bytes_after"] == 0
    assert all(row["output_tokens"] > 0 for row in result["samples"])
    path = Path("artifacts/v4/ci-cpu-smoke.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    from llm.experiments.snapshot import environment_snapshot
    from llm.benchmark.regression import check_regression
    baseline_path = os.getenv("FORGE_PERFORMANCE_BASELINE")
    if baseline_path:
        baseline = json.loads(Path(baseline_path).read_text(encoding="utf-8"))
        candidate = {**result, "hardware_fingerprint": environment_snapshot()["hardware_fingerprint"],
                     "throughput": result["tokens_per_second"]}
        regression = check_regression(baseline, candidate)
    else:
        regression = {"status": "INCONCLUSIVE", "reason": "No same-environment performance baseline configured", "promotion": "BLOCKED"}
    (path.parent / "ci-regression.json").write_text(json.dumps(regression, indent=2), encoding="utf-8")
    if regression["status"] == "FAILED":
        raise SystemExit("Measured performance regression detected")
    if regression["status"] == "INCONCLUSIVE":
        print("::warning::Performance comparison INCONCLUSIVE; no automatic promotion")
    print(
        json.dumps(
            {
                "status": "VERIFIED",
                "scope": "CPU functional inference smoke; no absolute performance gate",
                "output": str(path),
            }
        )
    )


if __name__ == "__main__":
    main()
