"""Equivalent-weight attention comparisons; CPU timings are not GPU claims."""

from dataclasses import replace
import statistics
import time
import torch
from .attention import CausalAttention
from .config import ModelConfig


def benchmark_attention(lengths=(128, 256), repeats=3, device="cpu"):
    if repeats < 1 or repeats > 100 or any(n < 1 or n > 4096 for n in lengths):
        raise ValueError("Bounded lengths 1..4096 and repeats 1..100 required")
    if device != "cpu" and not device.startswith("cuda"):
        raise ValueError("Only CPU/CUDA supported")
    if device.startswith("cuda") and not torch.cuda.is_available():
        return {"status": "SKIPPED", "reason": "CUDA unavailable", "results": []}
    results = []
    for heads in (4, 2, 1):
        config = ModelConfig(num_kv_heads=heads)
        reference = CausalAttention(config).to(device)
        for length in lengths:
            x = torch.randn(1, length, config.hidden_size, device=device)
            mask = torch.ones(1, length, dtype=torch.bool, device=device)
            expected = reference(x, mask)[0].detach()
            for backend in ("manual", "sdpa", "flash"):
                if backend == "flash" and not device.startswith("cuda"):
                    results.append(
                        {
                            "heads": heads,
                            "length": length,
                            "backend": backend,
                            "status": "SKIPPED",
                            "reason": "CUDA FlashAttention required",
                        }
                    )
                    continue
                module = CausalAttention(
                    replace(config, attention_backend="sdpa" if backend == "flash" else backend)
                )
                module.to(device).load_state_dict(reference.state_dict())
                forward, backward = [], []

                def sync():
                    if device.startswith("cuda"):
                        torch.cuda.synchronize()

                try:
                    # Force flash rather than silently reporting a fallback as flash.
                    from contextlib import nullcontext
                    from torch.nn.attention import sdpa_kernel, SDPBackend

                    context = sdpa_kernel(SDPBackend.FLASH_ATTENTION) if backend == "flash" else nullcontext()
                    with context:
                        if device.startswith("cuda"):
                            torch.cuda.reset_peak_memory_stats()
                        for iteration in range(repeats + 1):
                            module.zero_grad(set_to_none=True)
                            value = x.detach().requires_grad_(True)
                            sync()
                            start = time.perf_counter()
                            output = module(value, mask)[0]
                            sync()
                            middle = time.perf_counter()
                            output.square().mean().backward()
                            sync()
                            end = time.perf_counter()
                            if iteration:  # one warmup
                                forward.append(middle - start)
                                backward.append(end - middle)
                    mean = statistics.mean(forward)
                    results.append(
                        {
                            "status": "VERIFIED",
                            "heads": heads,
                            "length": length,
                            "backend": backend,
                            "device": device,
                            "forward_s": forward,
                            "backward_s": backward,
                            "tokens_per_second": length / mean,
                            "max_absolute_error": (output.detach() - expected).abs().max().item(),
                            "peak_allocated_bytes": torch.cuda.max_memory_allocated()
                            if device.startswith("cuda")
                            else None,
                            "dense_attention_matrix_bytes_estimate": config.num_heads
                            * length
                            * length
                            * x.element_size(),
                        }
                    )
                except RuntimeError as exc:
                    if backend != "flash":
                        raise
                    results.append(
                        {
                            "heads": heads,
                            "length": length,
                            "backend": backend,
                            "status": "SKIPPED",
                            "reason": str(exc)[:200],
                        }
                    )
    return {
        "status": "VERIFIED",
        "mode": "measured",
        "results": results,
        "comparison": "same weights within each head configuration; different head counts are different models",
        "cpu_peak_memory": "not measured; matrix byte count is an estimate",
    }
