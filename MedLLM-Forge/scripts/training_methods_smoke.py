"""Exercise all training entry points on random local weights; not a quality experiment."""

import json
from pathlib import Path
from backend.app.core.config import settings
from backend.app.schemas.contracts import TrainConfig
from llm.training.train import train


def main():
    import torch

    torch.set_num_threads(2)
    settings.model_id = "artifacts/tiny-qwen-fixture"
    settings.allow_downloads = False
    results = {}
    for method in ["full", "sft", "dpo", "grpo", "qlora"]:
        config = TrainConfig(
            dataset_id="fixture", method=method, max_steps=1, max_seq_length=64, gradient_accumulation_steps=1
        ).model_dump()
        try:
            results[method] = train(config, "datasets/synthetic/medical_device.jsonl", "fixture-" + method)
        except Exception as exc:
            results[method] = {"status": "FAILED", "error": type(exc).__name__, "detail": str(exc)}
        print(method, results[method], flush=True)
    Path("artifacts/fixture-training-methods.json").write_text(
        json.dumps(
            {
                "notice": "Random tiny model only; no pretrained or clinical quality claims",
                "results": results,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
