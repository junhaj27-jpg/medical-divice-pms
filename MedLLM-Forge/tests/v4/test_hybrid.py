import pytest
import torch
from llm.custom_model import MiniTransformer
from llm.hybrid import DevicePlan, HybridMiniTransformer


def test_cpu_placement_and_cache_match_base():
    base = MiniTransformer().eval()
    model = HybridMiniTransformer(base, DevicePlan()).eval()
    ids = torch.tensor([[1, 5, 6, 7]])
    expected = base(ids).logits
    torch.testing.assert_close(model(ids).logits, expected)
    first = model(ids[:, :2], use_cache=True)
    torch.testing.assert_close(model(ids[:, 2:], cache=first.cache).logits, expected[:, 2:])
    assert model.estimates["ram_bytes_estimate"] > 0
    with pytest.raises(MemoryError):
        HybridMiniTransformer(base, DevicePlan(ram_budget_bytes=1))


def test_gpu_requests_are_blocked_when_unavailable():
    if torch.cuda.is_available():
        pytest.skip("CPU-only rejection test")
    for mode in ("gpu", "weight_offload"):
        with pytest.raises(ValueError, match="CUDA"):
            HybridMiniTransformer(MiniTransformer(), DevicePlan(mode=mode))
