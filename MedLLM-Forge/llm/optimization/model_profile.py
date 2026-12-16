import math
from pathlib import Path
from llm.optimization.memory_estimator import ModelShape


def inspect_local_model(repository):
    from backend.app.core.config import settings

    if repository != settings.model_id:
        raise ValueError("Only configured model may be inspected")
    from huggingface_hub import snapshot_download
    from transformers import AutoConfig
    from safetensors import safe_open

    root = Path(snapshot_download(repository, local_files_only=True))
    config = AutoConfig.from_pretrained(root, local_files_only=True, trust_remote_code=False)
    if (
        config.model_type not in ("qwen2", "llama", "mistral", "gemma", "gemma2")
        or getattr(config, "num_local_experts", 0)
        or getattr(config, "n_routed_experts", 0)
    ):
        return {
            "status": "SKIPPED",
            "reason": "Unrecognized/MoE/MLA cache architecture; dense KV formula not applied",
        }
    parameters = 0
    for path in root.glob("*.safetensors"):
        with safe_open(path, framework="pt") as file:
            for key in file.keys():
                parameters += math.prod(file.get_slice(key).get_shape())
    if not parameters:
        raise ValueError("Safetensors weights not cached")
    shape = ModelShape(
        parameters=parameters,
        layers=config.num_hidden_layers,
        attention_heads=config.num_attention_heads,
        kv_heads=getattr(config, "num_key_value_heads", config.num_attention_heads),
        hidden_size=config.hidden_size,
        context_length=config.max_position_embeddings,
    )
    return {
        "status": "VERIFIED",
        "mode": "local_artifact_metadata",
        "repository": repository,
        "shape": shape.model_dump(),
        "model_type": config.model_type,
        "notes": "Counts stored tensors; tied weights counted once. Sliding-window effective cache may be smaller than full-context formula.",
    }
