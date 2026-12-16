import time
import torch
from llm.custom_model import MiniTransformer
from llm.custom_model.random_state import isolated_cpu_rng
from llm.inference_engine import CustomInferenceEngine, GenerationOptions
from llm.inference_engine.model_runner import ModelRunner
from .runner import HybridMiniTransformer, DevicePlan


async def evaluate_hybrid(
    mode="cpu", ram_budget_bytes=1024**3, gpu_budget_bytes=64 * 1024 * 1024, block_devices=None
):
    import psutil

    with isolated_cpu_rng(7):
        base = MiniTransformer()
    try:
        placed = HybridMiniTransformer(
            base, DevicePlan(mode, block_devices or {}, ram_budget_bytes, gpu_budget_bytes)
        )
    except (ValueError, MemoryError) as exc:
        return {"status": "BLOCKED", "mode": mode, "reason": str(exc), "execution_performed": False}
    engine = CustomInferenceEngine()
    await engine.load_model(runner=ModelRunner(placed))
    try:
        start = time.perf_counter()
        result = await engine.generate(
            "synthetic-hybrid", "Synthetic CAPA review", GenerationOptions(max_new_tokens=8)
        )
        elapsed = time.perf_counter() - start
        return {
            "status": "VERIFIED",
            "mode": mode,
            "placement_load_s": placed.load_s,
            "cpu_ram_rss_bytes": psutil.Process().memory_info().rss,
            "gpu_allocated_bytes": torch.cuda.memory_allocated()
            if mode != "cpu" and torch.cuda.is_available()
            else None,
            "cpu_gpu_transfer_s": placed.transfer_s,
            "total_response_s": elapsed,
            "tokens_per_second": result["output_tokens"] / elapsed,
            "token_ids": [t["token_id"] for t in result["tokens"]],
            "estimates": placed.estimates,
            "pretrained": False,
            "kv_bytes_after": engine.cache.bytes,
            "memory_limit_scope": "pre-load admission estimate, not an OS/cgroup hard memory limit",
        }
    finally:
        await engine.unload_model()
