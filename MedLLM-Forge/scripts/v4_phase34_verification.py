import asyncio
import json
from pathlib import Path
import psutil
import torch
from llm.compression.lab import compression_experiment
from llm.context.lab import evaluate_context
from llm.hybrid.lab import evaluate_hybrid
from llm.fault_tolerance.lab import run_fault_lab
from llm.research.source_analyzer import analyze, mermaid, answer_question
from llm.inference_engine import CustomInferenceEngine
from benchmark.replay import generate_workload, run_replay
from benchmark.replay.load_controller import resources_exceeded
from benchmark.replay.report_generator import write_report


async def main():
    torch.set_num_threads(1)
    directory = Path("artifacts/v4/phase34")
    if directory.exists():
        raise ValueError("Use a fresh experiment directory; existing evidence is immutable")
    directory.mkdir(parents=True)
    results = {}
    for method in ("magnitude", "structured", "fp32", "fp16", "bf16", "int8", "int4", "dynamic_int8"):
        results[method] = compression_experiment(directory / method, method)
    results["hybrid_cpu"] = await evaluate_hybrid()
    results["hybrid_gpu"] = await evaluate_hybrid("gpu")
    results["context"] = await evaluate_context([512, 1024], ["full", "rag"])
    results["fault"] = await run_fault_lab(directory / "fault")
    source = analyze("mini_transformer")
    (directory / "source-graph.mmd").write_text(mermaid(source), encoding="utf-8")
    results["source"] = {"status": source["status"], "symbols": len(source["symbols"]),
                         "answer": answer_question(source, "KV 캐시는 어느 클래스에서 관리하는가?")}
    # A second explicitly documented tiny run keeps guards active. It does not
    # reinterpret the earlier default 80%-RAM ABORTED run as a success.
    def tiny_budget():
        reasons = resources_exceeded(max_ram_percent=95, max_cpu_percent=95)
        if psutil.virtual_memory().available < 256 * 1024 * 1024:
            reasons.append("Minimum 256 MiB free RAM")
        return reasons
    engine = CustomInferenceEngine(max_active=1, max_batch_size=1)
    await engine.load_model()
    try:
        replay = await run_replay(generate_workload(2, ("A", "F")), engine, concurrency=1, resource_check=tiny_budget)
        replay["budget"] = {"max_host_ram_percent": 95, "minimum_free_ram_bytes": 256 * 1024 * 1024,
                            "max_host_cpu_percent": 95, "concurrency": 1, "requests": 2,
                            "scope": "explicit bounded Tiny follow-up; earlier default guard result preserved"}
        write_report(replay, directory / "tiny-replay")
        results["tiny_replay"] = replay
    finally:
        await engine.unload_model()
    Path("artifacts/v4/phase34-summary.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"compression_methods": list(results)[:8], "hybrid_gpu": results["hybrid_gpu"]["status"],
                      "fault_scenarios": len(results["fault"]["results"]), "tiny_replay": results["tiny_replay"]["status"]}))


if __name__ == "__main__":
    asyncio.run(main())
