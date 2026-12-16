import copy
from dataclasses import dataclass, field
import time
import uuid
import torch
from torch import nn
from torch.nn import functional as F
from llm.custom_model.model import ModelOutput
from llm.custom_model.kv_cache import KVCache


@dataclass(frozen=True)
class DevicePlan:
    mode: str = "cpu"
    block_devices: dict[int, str] = field(default_factory=dict)
    ram_budget_bytes: int = 1024**3
    gpu_budget_bytes: int = 64 * 1024 * 1024

    def estimate(self, model, context_tokens=128):
        if self.mode not in {"cpu", "gpu", "layer_map", "weight_offload"}:
            raise ValueError("Unsupported Mini Transformer placement mode")
        if min(self.ram_budget_bytes, self.gpu_budget_bytes) <= 0:
            raise ValueError("Positive RAM/GPU budgets required")
        if any(index not in range(len(model.blocks)) for index in self.block_devices):
            raise ValueError("Unknown block index")
        if self.mode in {"gpu", "weight_offload"} and self.block_devices:
            raise ValueError("Use explicit layer_map mode for a custom mapping")
        devices = {i: self.block_devices.get(i, "cpu") for i in range(len(model.blocks))}
        if self.mode in {"gpu", "weight_offload"}:
            devices = {i: "cuda:0" for i in range(len(model.blocks))}
        if self.mode == "cpu" and any(device != "cpu" for device in devices.values()):
            raise ValueError("CPU plan cannot request GPU blocks")
        for device in devices.values():
            if device == "cpu":
                continue
            if not device.startswith("cuda:") or not device[5:].isdigit():
                raise ValueError("Only explicit cpu/cuda:N placements supported")
            if not torch.cuda.is_available() or int(device[5:]) >= torch.cuda.device_count():
                raise ValueError("Requested CUDA device is unavailable")
        weights = sum(p.numel() * p.element_size() for p in model.parameters())
        per_layer_kv = 2 * context_tokens * model.config.num_kv_heads * model.config.head_dim * 4
        gpu = {}
        for index, device in devices.items():
            if device.startswith("cuda"):
                block_bytes = sum(p.numel() * p.element_size() for p in model.blocks[index].parameters())
                if self.mode == "weight_offload":
                    gpu[device] = max(gpu.get(device, 0), block_bytes + per_layer_kv)
                else:
                    gpu[device] = gpu.get(device, 0) + block_bytes + per_layer_kv
        if self.mode == "gpu":
            gpu["cuda:0"] += weights - sum(
                sum(p.numel() * p.element_size() for p in b.parameters()) for b in model.blocks
            )
        ram_estimate = int((weights + per_layer_kv * len(model.blocks)) * 1.25)
        if ram_estimate > self.ram_budget_bytes:
            raise MemoryError("Estimated model/cache RAM exceeds plan budget")
        for device, count in gpu.items():
            free, _ = torch.cuda.mem_get_info(device)
            if int(count * 1.25) > min(self.gpu_budget_bytes, free):
                raise MemoryError("Estimated CUDA weights/cache exceed available or configured budget")
        return {
            "ram_bytes_estimate": ram_estimate,
            "gpu_bytes_estimate": gpu,
            "devices": devices,
            "scope": "weights plus one request KV and 25% margin; runtime allocator peaks must be measured",
        }


class HybridMiniTransformer(nn.Module):
    """Own-model research placement. Tied embedding/head remain on one device."""

    def __init__(self, model, plan):
        super().__init__()
        started = time.perf_counter()
        self.estimates = plan.estimate(model, model.config.max_sequence_length)
        self.base = copy.deepcopy(model)
        self.base.cache_namespace = uuid.uuid4().hex
        self.config, self.plan = self.base.config, plan
        self.training_steps = self.base.training_steps
        self.transfer_s = 0.0
        self.endpoint_device = "cuda:0" if plan.mode == "gpu" else "cpu"
        self.base.embedding.to(self.endpoint_device)
        self.base.head.to(self.endpoint_device)
        self.base.norm.to(self.endpoint_device)
        for index, block in enumerate(self.base.blocks):
            block.to("cpu" if plan.mode == "weight_offload" else self.estimates["devices"][index])
        if torch.cuda.is_available():
            torch.cuda.synchronize()
        self.load_s = time.perf_counter() - started

    def _transfer(self, value, device):
        if str(value.device) == device:
            return value
        started = time.perf_counter()
        result = value.to(device)
        if value.is_cuda or result.is_cuda:
            torch.cuda.synchronize(result.device if result.is_cuda else value.device)
        self.transfer_s += time.perf_counter() - started
        return result

    def forward(
        self, input_ids, attention_mask=None, labels=None, cache=None, use_cache=False, return_attention=False
    ):
        offset = cache.length if cache else 0
        if offset + input_ids.shape[1] > self.config.max_sequence_length:
            raise ValueError("Context window exceeded")
        if cache and cache.signature != self.base.cache_namespace:
            raise ValueError("Cache belongs to another placement/model instance")
        ids = self._transfer(input_ids, self.endpoint_device)
        mask = (
            torch.ones_like(ids, dtype=torch.bool)
            if attention_mask is None
            else self._transfer(attention_mask.bool(), self.endpoint_device)
        )
        if cache:
            mask = torch.cat((cache.attention_mask.to(self.endpoint_device), mask), -1)
        x, pairs, attentions = self.base.embedding(ids), [], []
        for index, block in enumerate(self.base.blocks):
            device = self.estimates["devices"][index]
            if self.plan.mode == "weight_offload":
                started = time.perf_counter()
                block.to(device)
                if device.startswith("cuda"):
                    torch.cuda.synchronize(device)
                self.transfer_s += time.perf_counter() - started
            past = tuple(self._transfer(tensor, device) for tensor in cache.layers[index]) if cache else None
            x, pair, attention = block(
                self._transfer(x, device), self._transfer(mask, device), past, return_attention
            )
            if self.plan.mode == "weight_offload":
                pair = tuple(self._transfer(tensor, "cpu") for tensor in pair)
                x = self._transfer(x, "cpu")
                block.to("cpu")
            pairs.append(pair)
            if return_attention:
                attentions.append(attention)
        logits = self.base.head(self.base.norm(self._transfer(x, self.endpoint_device)))
        loss = None
        if labels is not None:
            if cache or labels.shape != input_ids.shape:
                raise ValueError("Training labels require full matching sequences")
            targets = labels[:, 1:].to(logits.device).masked_fill(~mask[:, 1:], -100)
            loss = F.cross_entropy(logits[:, :-1].reshape(-1, logits.shape[-1]), targets.reshape(-1))
        return ModelOutput(
            logits,
            loss,
            KVCache(tuple(pairs), mask, self.base.cache_namespace) if use_cache else None,
            tuple(attentions),
        )
