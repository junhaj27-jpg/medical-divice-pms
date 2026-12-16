import math
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator


class ModelShape(BaseModel):
    model_config = ConfigDict(extra="forbid")
    architecture: Literal["decoder_only_dense"] = "decoder_only_dense"
    parameters: int = Field(gt=0, le=2_000_000_000_000)
    layers: int = Field(gt=0, le=256)
    attention_heads: int = Field(gt=0, le=256)
    kv_heads: int = Field(gt=0, le=256)
    hidden_size: int = Field(gt=0, le=65536)
    context_length: int = Field(default=4096, gt=0, le=1_000_000)

    @model_validator(mode="after")
    def valid_shape(self):
        if self.hidden_size % self.attention_heads or self.attention_heads % self.kv_heads:
            raise ValueError("Attention head / KV head divisibility mismatch")
        return self

    @property
    def head_dim(self):
        return self.hidden_size // self.attention_heads


def kv_bytes(shape: ModelShape, sequence_length: int, batch_size: int, precision="fp16"):
    if precision not in {"fp16": 2, "bf16": 2, "fp8": 1}:
        raise ValueError("Unsupported KV precision")
    if not 1 <= sequence_length <= shape.context_length or not 1 <= batch_size <= 4096:
        raise ValueError("Invalid context or batch")
    per_token = (
        2 * shape.layers * shape.kv_heads * shape.head_dim * {"fp16": 2, "bf16": 2, "fp8": 1}[precision]
    )
    return {
        "mode": "theoretical",
        "bytes": per_token * sequence_length * batch_size,
        "bytes_per_token": per_token,
        "bytes_per_layer": per_token // shape.layers * sequence_length * batch_size,
        "head_dim": shape.head_dim,
        "measured_bytes": None,
        "architecture": shape.architecture,
    }


def estimate_memory(
    shape,
    sequence_length,
    batch_size,
    weight_bits=16,
    kv_precision="fp16",
    tensor_parallel=1,
    pipeline_parallel=1,
    overhead_ratio=0.2,
):
    if weight_bits not in (4, 8, 16, 32) or tensor_parallel < 1 or pipeline_parallel < 1:
        raise ValueError("Invalid precision or parallelism")
    if shape.attention_heads % tensor_parallel:
        raise ValueError("Attention heads must divide tensor parallel size")
    if pipeline_parallel > shape.layers:
        raise ValueError("Pipeline exceeds layer count")
    cache = kv_bytes(shape, sequence_length, batch_size, kv_precision)
    weights = math.ceil(shape.parameters * weight_bits / 8 / tensor_parallel / pipeline_parallel)
    local_kv_heads = max(1, math.ceil(shape.kv_heads / tensor_parallel))
    local_layers = math.ceil(shape.layers / pipeline_parallel)
    kv = (
        2
        * local_layers
        * local_kv_heads
        * shape.head_dim
        * sequence_length
        * batch_size
        * ({"fp16": 2, "bf16": 2, "fp8": 1}[kv_precision])
    )
    return {
        "mode": "estimated",
        "weights_bytes_per_gpu": weights,
        "kv_bytes_per_gpu": kv,
        "total_bytes_per_gpu": math.ceil((weights + kv) * (1 + overhead_ratio)),
        "global_kv_bytes": cache["bytes"],
        "measured_bytes": None,
        "assumptions": [
            "Uniform parameter partition estimate",
            "KV heads may be replicated when TP exceeds KV heads",
            "Quantization scales, allocator, communication workspace and activation memory approximated by margin",
        ],
    }
