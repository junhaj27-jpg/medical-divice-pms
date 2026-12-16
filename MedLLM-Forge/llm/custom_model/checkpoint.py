from pathlib import Path
import os
import uuid
import torch
from .config import ModelConfig
from .model import MiniTransformer
from .random_state import isolated_cpu_rng


def save_checkpoint(path, model, optimizer, step, metadata=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        torch.save(
            {
                "format_version": 1,
                "config": model.config.to_dict(),
                "model": model.state_dict(),
                "optimizer": optimizer.state_dict(),
                "step": step,
                "rng": torch.get_rng_state(),
                "metadata": metadata or {},
            },
            temporary,
        )
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def load_checkpoint(path):
    data = torch.load(path, map_location="cpu", weights_only=True)
    if data.get("format_version") != 1:
        raise ValueError("Unsupported checkpoint")
    # Model initialization must not change the RNG state used to resume training.
    with isolated_cpu_rng():
        model = MiniTransformer(ModelConfig(**data["config"]))
    model.load_state_dict(data["model"], strict=True)
    model.training_steps = data["step"]
    return model, data
