import subprocess
import sys
import re
from pydantic import BaseModel, Field, ConfigDict


class ServingConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gpu_memory_utilization: float = Field(default=0.7, gt=0, le=0.95)
    max_model_len: int = Field(default=2048, ge=128, le=131072)
    max_num_seqs: int = Field(default=8, ge=1, le=256)
    max_num_batched_tokens: int = Field(default=2048, ge=128, le=131072)
    tensor_parallel_size: int = Field(default=1, ge=1, le=16)
    pipeline_parallel_size: int = Field(default=1, ge=1, le=16)
    dtype: str = "half"
    quantization: str | None = None
    prefix_caching: bool | None = None
    chunked_prefill: bool | None = None


FLAGS = {
    "gpu_memory_utilization": "--gpu-memory-utilization",
    "max_model_len": "--max-model-len",
    "max_num_seqs": "--max-num-seqs",
    "max_num_batched_tokens": "--max-num-batched-tokens",
    "tensor_parallel_size": "--tensor-parallel-size",
    "pipeline_parallel_size": "--pipeline-parallel-size",
    "dtype": "--dtype",
    "quantization": "--quantization",
    "prefix_caching": "--enable-prefix-caching",
    "chunked_prefill": "--enable-chunked-prefill",
}


def supported_flags():
    from llm.optimization.hardware_detector import installed_source

    source = installed_source()
    if source["status"] != "VERIFIED":
        return {"status": "BLOCKED", "flags": [], "source": source}
    process = subprocess.run(
        [sys.executable, "-m", "vllm.entrypoints.openai.api_server", "--help"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    return {
        "status": "VERIFIED" if process.returncode == 0 else "FAILED",
        "flags": sorted(set(re.findall(r"--[a-z][a-z0-9-]+", process.stdout))),
        "source": source,
    }


def validate_config(config, shape, hardware, flags, quantization_artifacts=()):
    reasons = []
    if config.dtype not in ("half", "bfloat16", "float"):
        reasons.append("Unsupported dtype")
    if config.max_model_len > shape.context_length:
        reasons.append("Context exceeds model limit")
    if config.tensor_parallel_size * config.pipeline_parallel_size > hardware["gpu_count"]:
        reasons.append("Insufficient GPUs")
    if shape.attention_heads % config.tensor_parallel_size:
        reasons.append("Attention heads not divisible by TP")
    if config.pipeline_parallel_size > shape.layers:
        reasons.append("Pipeline exceeds layer count")
    if not config.chunked_prefill and config.max_num_batched_tokens < config.max_model_len:
        reasons.append("Unchunked prefill exceeds token budget")
    if config.dtype == "bfloat16" and not all(d["bf16"] for d in hardware["devices"]):
        reasons.append("BF16 unavailable on selected GPUs")
    if config.quantization is not None and config.quantization not in quantization_artifacts:
        reasons.append("No verified quantized model artifact")
    for key, value in config.model_dump().items():
        if value is False and "--no-" + FLAGS[key][2:] not in flags:
            reasons.append("Installed vLLM cannot explicitly disable " + FLAGS[key])
        if value not in (None, False) and FLAGS[key] not in flags:
            reasons.append("Installed vLLM does not expose " + FLAGS[key])
    return {"valid": not reasons, "reasons": reasons}


def cli_args(config, flags):
    args = []
    for key, value in config.model_dump().items():
        if value is None:
            continue
        flag = FLAGS[key]
        if value is False:
            flag = "--no-" + flag[2:]
        if flag not in flags:
            raise ValueError("Unverified vLLM flag: " + flag)
        args.append(flag)
        if not isinstance(value, bool):
            args.append(str(value))
    return args
