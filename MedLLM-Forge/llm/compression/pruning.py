import copy
from dataclasses import replace
import math
import torch
from torch import nn
from llm.custom_model.random_state import isolated_cpu_rng
import uuid


def magnitude_prune(model, ratio):
    if not 0 <= ratio <= 0.5:
        raise ValueError("Research pruning ratio must be 0..0.5")
    result = copy.deepcopy(model)
    result.cache_namespace = uuid.uuid4().hex
    weights = [p for p in result.parameters() if p.ndim == 2]
    total = sum(p.numel() for p in weights)
    count = math.floor(total * ratio)
    if count:
        values = torch.cat([p.detach().abs().flatten() for p in weights])
        selected = torch.argsort(values, stable=True)[:count]
        mask = torch.zeros(total, dtype=torch.bool, device=values.device)
        mask[selected] = True
        start = 0
        with torch.no_grad():
            for parameter in weights:
                parameter.view(-1)[mask[start : start + parameter.numel()]] = 0
                start += parameter.numel()
    return result


def structured_prune(model, ratio):
    if not 0 <= ratio <= 0.5:
        raise ValueError("Research pruning ratio must be 0..0.5")
    result = copy.deepcopy(model)
    result.cache_namespace = uuid.uuid4().hex
    keep = max(1, math.ceil(model.config.intermediate_size * (1 - ratio)))
    if keep == model.config.intermediate_size:
        return result
    result.config = replace(model.config, intermediate_size=keep)
    for block in result.blocks:
        ffn = block.ffn
        importance = (
            ffn.gate.weight.detach().abs().mean(1)
            + ffn.up.weight.detach().abs().mean(1)
            + ffn.down.weight.detach().abs().mean(0)
        )
        indices = importance.topk(keep).indices.sort().values
        device, dtype = ffn.gate.weight.device, ffn.gate.weight.dtype
        # Initialization is overwritten; preserve external RNG state.
        with isolated_cpu_rng():
            gate = nn.Linear(result.config.hidden_size, keep, bias=False, device=device, dtype=dtype)
            up = nn.Linear(result.config.hidden_size, keep, bias=False, device=device, dtype=dtype)
            down = nn.Linear(keep, result.config.hidden_size, bias=False, device=device, dtype=dtype)
        with torch.no_grad():
            gate.weight.copy_(ffn.gate.weight[indices])
            up.weight.copy_(ffn.up.weight[indices])
            down.weight.copy_(ffn.down.weight[:, indices])
        ffn.gate, ffn.up, ffn.down = gate, up, down
    return result
