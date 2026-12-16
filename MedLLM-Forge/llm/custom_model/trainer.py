import math
import torch
from .checkpoint import load_checkpoint, save_checkpoint
from .config import ModelConfig
from .model import MiniTransformer
from .tokenizer import ByteTokenizer
from .random_state import isolated_cpu_rng


def train_tiny(texts, output, steps=20, seed=7, learning_rate=0.003, resume=None):
    """Deterministic full-batch CPU teaching run, explicitly not a pretrained LLM."""
    if not texts or not 1 <= steps <= 10000 or not 0 < learning_rate < 1:
        raise ValueError("Nonempty corpus, bounded steps and learning rate required")
    tokenizer = ByteTokenizer()
    config = ModelConfig()
    encoded = [tokenizer.encode(text, eos=True) for text in texts]
    if any(len(row) > config.max_sequence_length for row in encoded):
        raise ValueError("Training row exceeds Tiny context; split explicitly")
    length = max(map(len, encoded))
    ids = torch.tensor([row + [0] * (length - len(row)) for row in encoded])
    mask = ids != 0
    with isolated_cpu_rng(seed):
        if resume:
            model, state = load_checkpoint(resume)
            if model.config != config:
                raise ValueError("Tiny trainer requires Tiny config")
            start = state["step"]
        else:
            model, state, start = MiniTransformer(config), None, 0
        optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate)
        if state:
            optimizer.load_state_dict(state["optimizer"])
            torch.set_rng_state(state["rng"])
        history = []
        model.train()
        for step in range(start, start + steps):
            optimizer.zero_grad(set_to_none=True)
            loss = model(ids, attention_mask=mask, labels=ids).loss
            loss.backward()
            norm = torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            if not torch.isfinite(loss) or not torch.isfinite(norm):
                raise FloatingPointError("Non-finite training values")
            optimizer.step()
            history.append({"step": step + 1, "loss": loss.item(), "perplexity": math.exp(loss.item())})
        save_checkpoint(
            output, model, optimizer, start + steps, {"source": "caller-provided text", "pretrained": False}
        )
    return {
        "status": "VERIFIED",
        "mode": "measured_cpu",
        "parameters": model.inspect()["parameters"],
        "history": history,
        "checkpoint": str(output),
        "pretrained": False,
    }
