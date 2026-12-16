"""Reproducible CPU measurements. No downloaded models or invented GPU numbers."""

import asyncio
import json
import platform
from pathlib import Path
import time
import torch
from llm.custom_model.trainer import train_tiny
from llm.custom_model.checkpoint import load_checkpoint
from llm.custom_model.attention_lab import benchmark_attention
from llm.custom_model.generation import generate
from llm.serving.dynamic_batching import DynamicBatcher, custom_model_executor
from kernels.benchmark import benchmark as kernel_benchmark

ROOT = Path("artifacts/v3")


def write(name, value):
    (ROOT / name).write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")


async def batches(model):
    rows = [list(range(3, 3 + length)) for length in (8, 20, 40, 60)]
    executor = custom_model_executor(model)
    results = {}
    await executor(rows)
    for mode in ("single", "static", "dynamic"):
        samples = []
        for _ in range(5):
            start = time.perf_counter()
            if mode == "single":
                outputs = [(await executor([row]))[0] for row in rows]
            elif mode == "static":
                outputs = await executor(rows)
            else:
                batcher = DynamicBatcher(executor, max_batch_size=4, max_batch_tokens=256, max_wait_ms=2)
                try:
                    outputs = await asyncio.gather(*(batcher.submit(row) for row in rows))
                finally:
                    await batcher.close()
            samples.append(time.perf_counter() - start)
        results[mode] = {
            "samples_s": samples,
            "requests_per_second": 4 * len(samples) / sum(samples),
            "next_tokens": [max(range(len(row)), key=row.__getitem__) for row in outputs],
        }
    assert len({tuple(row["next_tokens"]) for row in results.values()}) == 1
    return {
        "status": "VERIFIED",
        "scope": "Tiny CPU next-token prefill; 4 prompts, 5 repeats; not end-to-end vLLM",
        "prompt_lengths": list(map(len, rows)),
        "results": results,
        "vllm": {"status": "SKIPPED", "reason": "No installed GPU vLLM runtime"},
    }


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(1)
    torch.manual_seed(7)
    write(
        "environment.json",
        {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "platform": platform.platform(),
            "cuda_available": torch.cuda.is_available(),
            "cpu_threads": 1,
            "pretrained": False,
        },
    )
    report = train_tiny(
        [
            "Synthetic CAPA evidence requires review.",
            "Approval requires an expert review record.",
            "Do not invent missing source evidence.",
        ],
        ROOT / "tiny.pt",
        steps=20,
    )
    write("tiny-training.json", report)
    model, state = load_checkpoint(ROOT / "tiny.pt")
    model.eval()
    write("architecture.json", model.inspect() | {"trained_steps": state["step"], "pretrained": False})
    write("attention-cpu.json", benchmark_attention([128, 256, 512], repeats=3))
    prompt = torch.tensor([list(range(3, 35))])
    cache_results = {}
    for cached in (False, True):
        options = dict(max_new_tokens=16, eos_id=None, use_cache=cached)
        list(generate(model, prompt, **options))
        samples = []
        for _ in range(5):
            start = time.perf_counter()
            tokens = list(generate(model, prompt, **options))
            samples.append(time.perf_counter() - start)
        cache_results[str(cached)] = {"samples_s": samples, "tokens": tokens}
    assert cache_results["False"]["tokens"] == cache_results["True"]["tokens"]
    write(
        "kv-cache-cpu.json",
        {
            "status": "VERIFIED",
            "scope": "Tiny CPU greedy decode; 32 input + 16 output tokens",
            "results": cache_results,
        },
    )
    write("batching-cpu.json", asyncio.run(batches(model)))
    write("kernels-cpu.json", kernel_benchmark())
    print(
        json.dumps(
            {
                "status": "VERIFIED",
                "parameters": report["parameters"],
                "initial_loss": report["history"][0]["loss"],
                "final_loss": report["history"][-1]["loss"],
                "artifacts": str(ROOT),
            }
        )
    )


if __name__ == "__main__":
    main()
