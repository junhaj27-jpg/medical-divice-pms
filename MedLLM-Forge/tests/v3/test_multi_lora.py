from concurrent.futures import ThreadPoolExecutor
import torch
import pytest
from llm.custom_model import MiniTransformer
from llm.serving.multi_lora import AdapterRegistry, fingerprint


def test_adapter_isolation_and_base_compatibility():
    model = MiniTransformer().eval()
    registry = AdapterRegistry(model)
    name = "blocks.0.attention.q.weight"
    a = torch.randn(2, 64)
    b = torch.randn(64, 2)
    registry.register("a:1", registry.base_fingerprint, {name: (a, b, 1)}, trained=False)
    registry.register("b:1", registry.base_fingerprint, {name: (a, -b, 1)}, trained=False)
    registry.activate("a:1")
    registry.activate("b:1")
    ids = torch.tensor([[1, 6, 7, 8]])
    original = model(ids).logits.detach().clone()
    expected = {key: registry.forward(ids, key).logits.detach() for key in ("a:1", "b:1")}

    def run(key):
        return key, registry.forward(ids, key).logits.detach()

    with ThreadPoolExecutor(max_workers=2) as pool:
        for key, logits in pool.map(run, ["a:1", "b:1"] * 3):
            torch.testing.assert_close(logits, expected[key])
    torch.testing.assert_close(model(ids).logits, original)
    assert fingerprint(model) == registry.base_fingerprint
    assert not torch.allclose(expected["a:1"], expected["b:1"])
    registry.activate("a:1", False)
    with pytest.raises(ValueError):
        registry.forward(ids, "a:1")
    with pytest.raises(ValueError):
        registry.register("wrong", "other-base", {name: (a, b, 1)})
    assert all(not row["trained"] for row in registry.list())
