from dataclasses import replace
import torch
import pytest
from llm.custom_model import ByteTokenizer, MiniTransformer, ModelConfig
from llm.custom_model.normalization import RMSNorm
from llm.custom_model.rotary_embedding import apply_rope
from llm.custom_model.generation import generate
from llm.custom_model.checkpoint import load_checkpoint
from llm.custom_model.trainer import train_tiny


@pytest.fixture(autouse=True)
def cpu_threads():
    old = torch.get_num_threads()
    torch.set_num_threads(1)
    yield
    torch.set_num_threads(old)


@pytest.mark.parametrize("kv_heads", [1, 2, 4])
def test_causal_cache_and_sdpa(kv_heads):
    torch.manual_seed(10)
    config = ModelConfig(num_kv_heads=kv_heads)
    model = MiniTransformer(config).eval()
    other = MiniTransformer(replace(config, attention_backend="sdpa")).eval()
    other.load_state_dict(model.state_dict())
    ids = torch.randint(3, 259, (2, 9))
    full = model(ids, return_attention=True)
    torch.testing.assert_close(full.logits, other(ids).logits, atol=1e-6, rtol=1e-5)
    changed = ids.clone()
    changed[:, 5:] = 4
    torch.testing.assert_close(full.logits[:, :5], model(changed).logits[:, :5])
    prefix = model(ids[:, :5], use_cache=True)
    suffix = model(ids[:, 5:], cache=prefix.cache, use_cache=True)
    torch.testing.assert_close(full.logits[:, 5:], suffix.logits, atol=1e-6, rtol=1e-5)
    assert suffix.cache.length == 9
    assert suffix.cache.bytes == 2 * 2 * kv_heads * 9 * config.head_dim * 4 * config.num_layers
    assert torch.count_nonzero(torch.triu(full.attentions[0], diagonal=1)) == 0


def test_padding_gradients_and_attention():
    model = MiniTransformer()
    ids = torch.tensor([[1, 5, 6, 0], [1, 7, 8, 9]])
    mask = ids != 0
    output = model(ids, attention_mask=mask, labels=ids, return_attention=True)
    output.loss.backward()
    assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters())
    assert output.attentions[0][0, :, :, -1].count_nonzero() == 0
    assert output.logits.shape == (2, 4, 259)
    assert model.head.weight is model.embedding.weight


def test_rope_and_rmsnorm():
    x = torch.randn(2, 4, 8, 16)
    rotated = apply_rope(x, torch.arange(8))
    torch.testing.assert_close(x.square().sum(-1), rotated.square().sum(-1))
    torch.testing.assert_close(rotated[:, :, 0], x[:, :, 0])
    norm = RMSNorm(16)
    torch.testing.assert_close(norm(x), x * torch.rsqrt(x.square().mean(-1, keepdim=True) + 1e-6))


def test_tokenizer_generation_and_validation():
    tokenizer = ByteTokenizer()
    text = "의료기기 RA 문서: synthetic ✓"
    assert tokenizer.decode(tokenizer.encode(text, eos=True)) == text
    model = MiniTransformer().eval()
    ids = torch.tensor([[1, 8, 9]])
    options = dict(max_new_tokens=12, temperature=0.7, top_k=20, top_p=0.9, eos_id=None, seed=42)
    assert list(generate(model, ids, **options)) == list(generate(model, ids, use_cache=False, **options))
    assert list(generate(model, ids, cancelled=lambda: True)) == []
    with pytest.raises(ValueError):
        list(generate(model, ids, max_new_tokens=128))
    with pytest.raises(ValueError):
        ModelConfig(num_kv_heads=3)


def test_training_checkpoint_resume_matches_uninterrupted(tmp_path):
    corpus = ["Synthetic CAPA record.", "Review evidence before approval."]
    whole = train_tiny(corpus, tmp_path / "whole.pt", steps=6)
    train_tiny(corpus, tmp_path / "part.pt", steps=3)
    resumed = train_tiny(corpus, tmp_path / "resumed.pt", steps=3, resume=tmp_path / "part.pt")
    a, _ = load_checkpoint(tmp_path / "whole.pt")
    b, state = load_checkpoint(tmp_path / "resumed.pt")
    for key, value in a.state_dict().items():
        torch.testing.assert_close(value, b.state_dict()[key], rtol=0, atol=0)
    assert state["step"] == 6
    assert whole["history"][-1]["loss"] < whole["history"][0]["loss"]
    assert resumed["pretrained"] is False
