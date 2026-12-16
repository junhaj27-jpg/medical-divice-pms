import copy
import json
import math
from pathlib import Path
import time
import torch
from llm.custom_model import ByteTokenizer, MiniTransformer
from .pruning import magnitude_prune, structured_prune
from .quantization import weight_only, WeightOnlyLinear


def evaluate(model, text, repeats=5):
    import psutil

    tokenizer = ByteTokenizer()
    ids = torch.tensor([tokenizer.encode(text, eos=True)], device=next(model.parameters()).device)
    model.eval()
    with torch.inference_mode():
        output = model(ids, labels=ids)
        loss = output.loss.float().item()
        accuracy = (output.logits[:, :-1].argmax(-1) == ids[:, 1:]).float().mean().item()
        times = []
        for _ in range(repeats):
            start = time.perf_counter()
            model(ids)
            if ids.is_cuda:
                torch.cuda.synchronize()
            times.append(time.perf_counter() - start)
    return {
        "perplexity": math.exp(loss),
        "loss": loss,
        "next_token_accuracy": accuracy,
        "latency_samples_s": times,
        "prefill_tokens_per_second": len(ids[0]) * len(times) / sum(times),
        "process_rss_bytes": psutil.Process().memory_info().rss,
        "vram_allocated_bytes": torch.cuda.memory_allocated() if ids.is_cuda else None,
        "quality_scope": "provided synthetic byte-token next-token targets; not clinical task accuracy",
    }


def compression_experiment(directory, method="magnitude", ratios=(0, 0.1, 0.2, 0.3, 0.4, 0.5), model=None):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    if model is None:
        with torch.random.fork_rng():
            torch.manual_seed(7)
            model = MiniTransformer()
    original_count = sum(p.numel() for p in model.parameters())
    results = []
    if method not in {"magnitude", "structured", "fp32", "fp16", "bf16", "int8", "int4", "dynamic_int8"}:
        raise ValueError("Unsupported compression method; use the existing distillation trainer separately")
    trials = ratios if method in {"magnitude", "structured"} else (0,)
    for ratio in trials:
        row = {"method": method, "ratio": ratio, "original_parameters": original_count}
        try:
            if method == "magnitude":
                compressed = magnitude_prune(model, ratio)
            elif method == "structured":
                compressed = structured_prune(model, ratio)
            elif method in {"int8", "int4"}:
                compressed = weight_only(model, 8 if method == "int8" else 4)
            elif method == "dynamic_int8":
                compressed = torch.ao.quantization.quantize_dynamic(
                    copy.deepcopy(model).cpu(), {torch.nn.Linear}, dtype=torch.qint8
                )
            else:
                dtype = {"fp32": torch.float32, "fp16": torch.float16, "bf16": torch.bfloat16}[method]
                compressed = copy.deepcopy(model).to(dtype=dtype)
            path = directory / f"{method}-{ratio:.2f}.pt"
            torch.save(
                {
                    "config": compressed.config.to_dict(),
                    "method": method,
                    "state_dict": compressed.state_dict(),
                },
                path,
            )
            weights = [p.detach() for p in compressed.parameters()]
            for layer in compressed.modules():
                if isinstance(layer, WeightOnlyLinear):
                    weights.append(layer.weight)
                elif isinstance(layer, torch.ao.nn.quantized.dynamic.Linear):
                    weights.append(layer.weight().dequantize())
            row.update(
                status="VERIFIED",
                trainable_parameter_elements=sum(p.numel() for p in compressed.parameters()),
                logical_weight_elements=sum(p.numel() for p in weights),
                nonzero_elements=sum(torch.count_nonzero(p).item() for p in weights),
                disk_bytes=path.stat().st_size,
                intermediate_size=compressed.config.intermediate_size,
                **evaluate(compressed, "Synthetic independent CAPA review evidence."),
            )
            row["speedup_claim"] = (
                "none; compare saved measurements, sparsity alone does not reduce dense compute"
            )
            row["weight_only_forward"] = "reference dequantization" if method in {"int8", "int4"} else None
        except (RuntimeError, NotImplementedError) as exc:
            row.update(status="BLOCKED", reason=type(exc).__name__ + ": " + str(exc)[:200])
        results.append(row)
    result = {
        "status": "BLOCKED" if all(row["status"] == "BLOCKED" for row in results) else "PARTIAL" if any(row["status"] != "VERIFIED" for row in results) else "VERIFIED",
        "mode": "measured_cpu",
        "results": results,
        "pretrained": False,
        "ram_scope": "process RSS snapshots; not isolated model allocation or measured peak",
    }
    (directory / "compression-results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result
