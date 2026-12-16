import json
import sys
import time
from pathlib import Path


def run(spec):
    if spec["kind"] == "profiler_cpu":
        from llm.benchmark.profiler import profile_cpu

        return profile_cpu(spec["config"].get("steps", 3))
    if spec["kind"] == "cpu_fixture":
        import torch

        torch.set_num_threads(int(spec["config"].get("threads", 1)))
        size = 128
        matrix = torch.ones(size, size)
        for _ in range(2):
            torch.mm(matrix, matrix)
        times = []
        for _ in range(5):
            start = time.perf_counter()
            result = torch.mm(matrix, matrix)
            times.append(time.perf_counter() - start)
        from llm.benchmark.runner import percentile

        correct = bool(torch.allclose(result, torch.full_like(result, 128)))
        return {
            "status": "VERIFIED",
            "mode": "measured_cpu_operator_fixture",
            "throughput": 5 / sum(times),
            "ttft_s": None,
            "p95_s": percentile(times, 95),
            "memory_bytes": None,
            "error_rate": 0.0,
            "quality_pass": correct,
            "times_s": times,
            "limitations": "CPU matmul fixture; not LLM GPU optimization",
        }
    from llm.optimization.gpu_trial import run_gpu_trial

    return run_gpu_trial(spec)


if __name__ == "__main__":
    spec = json.loads(Path(sys.argv[1]).read_text())
    try:
        result = run(spec)
    except Exception as exc:
        result = {
            "status": "FAILED",
            "reason": "OOM" if "out of memory" in str(exc).lower() else type(exc).__name__,
        }
    Path(spec["output"]).write_text(json.dumps(result), encoding="utf-8")
