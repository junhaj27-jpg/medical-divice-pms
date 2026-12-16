from pathlib import Path
import time
import uuid


def profile_cpu(steps=3):
    if not 1 <= steps <= 20:
        raise ValueError("Profiler step limit")
    import torch
    from torch.profiler import profile, ProfilerActivity, record_function

    torch.set_num_threads(2)
    x = torch.ones(128, 128)
    start = time.perf_counter()
    for _ in range(steps):
        torch.mm(x, x)
    baseline = time.perf_counter() - start
    with profile(activities=[ProfilerActivity.CPU], record_shapes=True, profile_memory=True) as profiler:
        start = time.perf_counter()
        for _ in range(steps):
            with record_function("forge_matmul_fixture"):
                torch.mm(x, x)
        profiled = time.perf_counter() - start
    target = Path("artifacts/profiler") / uuid.uuid4().hex
    target.mkdir(parents=True)
    trace = target / "trace.json"
    profiler.export_chrome_trace(str(trace))
    operators = [
        {
            "name": e.key,
            "cpu_time_us": e.cpu_time_total,
            "self_cpu_time_us": e.self_cpu_time_total,
            "cpu_memory_bytes": e.cpu_memory_usage,
            "count": e.count,
            "cuda_time_us": None,
        }
        for e in profiler.key_averages()
    ]
    operators.sort(key=lambda e: e["self_cpu_time_us"], reverse=True)
    return {
        "status": "VERIFIED",
        "mode": "measured_cpu_operator_fixture",
        "operators": operators,
        "trace_path": str(trace),
        "baseline_s": baseline,
        "profiled_s": profiled,
        "profiler_overhead_s": profiled - baseline,
        "cuda": False,
        "limitations": "CPU operator fixture; no model/kernel/GPU bottleneck conclusion",
    }
