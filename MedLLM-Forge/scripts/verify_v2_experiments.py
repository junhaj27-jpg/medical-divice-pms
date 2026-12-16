"""Actual local fixture experiments. No pretrained quality or GPU speedup claims."""

import asyncio
import json
from pathlib import Path


def save(name, value):
    path = Path("artifacts/v2") / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def main():
    from llm.optimization.hardware_detector import detect_hardware
    from llm.optimization.auto_tuner import TuningBudget, tune
    from llm.benchmark.profiler import profile_cpu
    from scripts.offline_model_smoke import main as fixture
    from llm.training.distillation_trainer import train_distillation, DistillationConfig
    import torch

    save("hardware.json", detect_hardware())
    save(
        "optimization-cpu.json",
        tune(TuningBudget(max_trials=2, timeout_s=60, trial_timeout_s=20, cpu_fixture=True)),
    )
    save("profiler-cpu.json", profile_cpu(steps=3))
    asyncio.run(fixture())
    import uuid

    config = DistillationConfig(
        teacher="artifacts/tiny-qwen-fixture",
        student="artifacts/tiny-qwen-fixture",
        output="artifacts/distillation/" + uuid.uuid4().hex,
        licenses_approved=True,
        output_training_allowed=True,
        steps=2,
    )
    ids = torch.tensor([[3, 6, 7, 8, 9, 2]])
    result = train_distillation(config, [{"input_ids": ids, "labels": ids.clone()}])
    result["fixture_notice"] = (
        "Identical random tiny Qwen2 teacher/student; real gradients, not teacher quality retention"
    )
    save("distillation.json", result)
    print("Saved actual V2 CPU experiments to artifacts/v2", flush=True)


if __name__ == "__main__":
    main()
