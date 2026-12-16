import torch
from llm.custom_model import MiniTransformer
from llm.compression.pruning import magnitude_prune, structured_prune
from llm.compression.quantization import WeightOnlyLinear, weight_only


def test_magnitude_sparsity_is_not_parameter_reduction():
    model = MiniTransformer()
    compressed = magnitude_prune(model, 0.5)
    assert sum(p.numel() for p in model.parameters()) == sum(p.numel() for p in compressed.parameters())
    assert sum(torch.count_nonzero(p).item() for p in compressed.parameters()) < sum(
        torch.count_nonzero(p).item() for p in model.parameters()
    )
    assert model.embedding.weight is model.head.weight
    assert torch.isfinite(compressed(torch.tensor([[1, 5, 6]])).logits).all()


def test_structured_pruning_reduces_real_channels_and_parameters():
    model = MiniTransformer()
    compressed = structured_prune(model, 0.5)
    assert compressed.config.intermediate_size == model.config.intermediate_size // 2
    assert sum(p.numel() for p in compressed.parameters()) < sum(p.numel() for p in model.parameters())
    assert compressed(torch.tensor([[1, 5, 6]])).logits.shape == (1, 3, 259)


def test_int4_real_packing_odd_dimensions_and_error():
    weight = torch.randn(7, 17)
    module = WeightOnlyLinear(weight, bits=4)
    assert module.packed.dtype == torch.uint8 and module.packed.shape == (7, 9)
    assert module.packed.numel() < weight.numel()
    assert (module.weight - weight).abs().max() <= weight.abs().max() / 7 + 1e-5
    x = torch.randn(2, 17)
    torch.testing.assert_close(module(x), torch.nn.functional.linear(x, module.weight))
    model = weight_only(MiniTransformer(), 8)
    assert torch.isfinite(model(torch.tensor([[1, 5, 6]])).logits).all()
