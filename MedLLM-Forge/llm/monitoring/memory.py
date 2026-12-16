import csv
import gc
import json
from pathlib import Path
import statistics
import time
import torch


def snapshot(condition, iteration, engine=None):
    import psutil

    row = {
        "timestamp": time.time(),
        "condition": condition,
        "iteration": iteration,
        "process_rss_bytes": psutil.Process().memory_info().rss,
        "kv_cache_bytes": engine.cache.bytes if engine else 0,
        "model_weight_bytes": sum(p.numel() * p.element_size() for p in engine.runner.model.parameters())
        if engine and engine.runner
        else 0,
        "allocated_bytes": None,
        "reserved_bytes": None,
        "peak_allocated_bytes": None,
        "peak_reserved_bytes": None,
        "active_tensor_bytes": None,
        "inactive_split_bytes": None,
        "gpu_process_bytes": None,
        "gpu_utilization_samples": [],
    }
    if torch.cuda.is_available():
        torch.cuda.synchronize()
        stats = torch.cuda.memory_stats()
        row.update(
            allocated_bytes=torch.cuda.memory_allocated(),
            reserved_bytes=torch.cuda.memory_reserved(),
            peak_allocated_bytes=torch.cuda.max_memory_allocated(),
            peak_reserved_bytes=torch.cuda.max_memory_reserved(),
            active_tensor_bytes=stats.get("active_bytes.all.current"),
            inactive_split_bytes=stats.get("inactive_split_bytes.all.current"),
        )
        try:
            import os
            import pynvml

            pynvml.nvmlInit()
            process_bytes, supported = 0, True
            for index in range(pynvml.nvmlDeviceGetCount()):
                handle = pynvml.nvmlDeviceGetHandleByIndex(index)
                try:
                    utilization = pynvml.nvmlDeviceGetUtilizationRates(handle).gpu
                    row["gpu_utilization_samples"].append({"nvml_index": index, "utilization_percent": utilization})
                    for process in pynvml.nvmlDeviceGetComputeRunningProcesses(handle):
                        if process.pid == os.getpid():
                            value = process.usedGpuMemory
                            if isinstance(value, int) and 0 <= value < 2 ** 60:
                                process_bytes += value
                            else:
                                supported = False
                except Exception:
                    supported = False
            row["gpu_process_bytes"] = process_bytes if supported else None
        except Exception:
            pass
    return row


def analyze_timeline(rows, minimum_samples=10, growth_threshold_bytes=1024 * 1024):
    if len({row["condition"] for row in rows}) != 1:
        return {"status": "INCONCLUSIVE", "reason": "Only identical conditions can be compared"}
    if len(rows) < minimum_samples:
        return {"status": "INCONCLUSIVE", "reason": "Insufficient repeated measurements"}
    gpu = all(row.get("allocated_bytes") is not None for row in rows)
    metric = "allocated_bytes" if gpu else "process_rss_bytes"
    values = [row[metric] for row in rows]
    x = list(range(len(values)))
    mean_x, mean_y = statistics.mean(x), statistics.mean(values)
    slope = sum((i - mean_x) * (v - mean_y) for i, v in zip(x, values)) / sum((i - mean_x) ** 2 for i in x)
    increases = sum(b > a for a, b in zip(values, values[1:])) / (len(values) - 1)
    suspected = slope > 0 and values[-1] - values[0] > growth_threshold_bytes and increases >= 0.8
    return {
        "status": "VERIFIED",
        "metric": metric,
        "samples": len(rows),
        "slope_bytes_per_iteration": slope,
        "net_growth_bytes": values[-1] - values[0],
        "strict_increase_fraction": increases,
        "suspected_leak": bool(suspected),
        "diagnosis": "sustained growth requires investigation"
        if suspected
        else "no sustained growth under this test",
        "gpu_analysis": "measured current-process allocator" if gpu else "SKIPPED: CUDA unavailable",
        "limitation": "RSS/allocator trend is evidence of suspicion, not proof of tensor ownership or root cause. Reserved cache alone is not a leak.",
    }


async def run_memory_analysis(output, repeats=10, scenario="load_unload"):
    from llm.inference_engine import CustomInferenceEngine, GenerationOptions

    if not 10 <= repeats <= 100 or scenario not in {
        "load_unload",
        "inference",
        "cancel",
        "timeout",
        "exception",
    }:
        raise ValueError("Use 10..100 repeated local measurements and a supported scenario")
    directory = Path(output)
    directory.mkdir(parents=True, exist_ok=True)
    engine = CustomInferenceEngine()
    rows = []
    try:
        for iteration in range(repeats + 3):
            if not engine.runner:
                await engine.load_model()
            if scenario == "cancel":
                stream = engine.stream_generate("synthetic", "Synthetic cancellation")
                event = await anext(stream)
                await engine.cancel_request(event["id"], "synthetic")
                async for _ in stream:
                    pass
            elif scenario == "timeout":
                await engine.generate(
                    "synthetic", "Synthetic timeout", GenerationOptions(timeout_seconds=0.000001)
                )
            elif scenario == "exception":
                original = engine.runner.run

                def fail(*args):
                    raise RuntimeError("isolated synthetic exception")

                engine.runner.run = fail
                await engine.generate("synthetic", "Synthetic failure")
                engine.runner.run = original
            else:
                await engine.generate(
                    "synthetic", "Synthetic memory test", GenerationOptions(max_new_tokens=4)
                )
            if scenario == "load_unload":
                await engine.unload_model()
            gc.collect()
            if iteration >= 3:
                rows.append(snapshot(scenario, iteration - 3, engine))
    finally:
        await engine.unload_model()
    summary = analyze_timeline(rows)
    summary["scenario"] = scenario
    summary["warmup_iterations_excluded"] = 3
    with (directory / "memory_timeline.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows({key: json.dumps(value) if isinstance(value, (list, dict)) else value for key, value in row.items()} for row in rows)
    (directory / "memory_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (directory / "memory_report.md").write_text(
        "# 메모리 분석\n\n동일 합성 조건에서 warmup 3회를 제외하고 반복 측정했습니다. GPU 미지원 항목은 null입니다.\n\n```json\n"
        + json.dumps(summary, indent=2, ensure_ascii=False)
        + "\n```\n",
        encoding="utf-8",
    )
    return {**summary, "timeline": rows}
