import asyncio
import json
from pathlib import Path
import torch
from benchmark.replay import generate_workload, run_replay
from benchmark.replay.report_generator import write_report
from llm.inference_engine import CustomInferenceEngine
from llm.monitoring.memory import run_memory_analysis


async def main():
    torch.set_num_threads(1)
    directory = Path("artifacts/v4/phase2")
    directory.mkdir(parents=True, exist_ok=True)
    engine = CustomInferenceEngine()
    await engine.load_model()
    try:
        replay = await run_replay(generate_workload(8, ("A", "B", "C", "F")), engine, concurrency=2, pattern="mixed")
        write_report(replay, directory / "replay")
    finally:
        await engine.unload_model()
    summaries = {}
    for scenario in ("load_unload", "cancel", "timeout", "exception"):
        summaries[scenario] = await run_memory_analysis(directory / "memory" / scenario, repeats=10, scenario=scenario)
    (directory / "summary.json").write_text(json.dumps({"replay": replay["summary"], "memory": summaries,
        "gpu": {"status": "SKIPPED", "reason": "CUDA unavailable"}}, indent=2), encoding="utf-8")
    print(json.dumps({"replay_status": replay["status"], "completed": replay["summary"]["completed"],
                      "memory_scenarios": list(summaries), "gpu": "SKIPPED"}))


if __name__ == "__main__":
    asyncio.run(main())
