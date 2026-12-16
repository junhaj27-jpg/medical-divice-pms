import copy
import uuid
import torch
from torch import nn
from torch.nn import functional as F


class WeightOnlyLinear(nn.Module):
    """Real packed INT4/INT8 storage with reference dequantization during forward.

    This saves stored weights; it is not an optimized integer GEMM speed claim.
    """

    def __init__(self, weight, bits=8):
        super().__init__()
        if bits not in (4, 8) or weight.ndim != 2:
            raise ValueError("INT4/INT8 2D weight required")
        self.bits, self.out_features, self.in_features = bits, *weight.shape
        levels = 7 if bits == 4 else 127
        scales = weight.detach().float().abs().amax(1, keepdim=True).clamp_min(1e-8) / levels
        quantized = (weight.detach().float() / scales).round().clamp(-levels, levels).to(torch.int8)
        if bits == 4:
            encoded = (quantized + 8).to(torch.uint8)
            if encoded.shape[1] % 2:
                encoded = F.pad(encoded, (0, 1), value=8)
            packed = encoded[:, 0::2] | (encoded[:, 1::2] << 4)
        else:
            packed = quantized
        self.register_buffer("packed", packed)
        self.register_buffer("scales", scales)

    @property
    def weight(self):
        if self.bits == 4:
            low, high = self.packed & 15, self.packed >> 4
            quantized = torch.stack((low, high), -1).flatten(1)[:, : self.in_features].to(torch.int16) - 8
        else:
            quantized = self.packed
        return quantized.float() * self.scales

    def forward(self, x):
        return F.linear(x, self.weight.to(dtype=x.dtype))


def weight_only(model, bits):
    result = copy.deepcopy(model)
    result.cache_namespace = uuid.uuid4().hex
    for module in list(result.modules()):
        for name, child in list(module.named_children()):
            if isinstance(child, nn.Linear):
                setattr(module, name, WeightOnlyLinear(child.weight, bits))
    return result
