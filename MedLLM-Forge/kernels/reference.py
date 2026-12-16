import torch
from torch.nn import functional as F
from llm.custom_model.rotary_embedding import apply_rope


def vector_add(a, b):
    if a.shape != b.shape:
        raise ValueError("Matching vector shapes required")
    return a + b


def matmul(a, b):
    if a.ndim != 2 or b.ndim != 2 or a.shape[1] != b.shape[0]:
        raise ValueError("Compatible 2D matrices required")
    return a @ b


def softmax(x):
    return torch.softmax(x.float(), -1).to(x.dtype)


def rmsnorm(x, weight, eps=1e-6):
    if weight.shape != (x.shape[-1],) or eps <= 0:
        raise ValueError("Invalid RMSNorm weight or epsilon")
    value = x.float()
    return (value * torch.rsqrt(value.square().mean(-1, keepdim=True) + eps)).to(x.dtype) * weight


def swiglu(gate, up):
    if gate.shape != up.shape:
        raise ValueError("Matching SwiGLU inputs required")
    return F.silu(gate) * up


def rope(x, positions, theta=10000):
    if x.shape[-1] % 2 or positions.numel() != x.shape[-2] or theta <= 0:
        raise ValueError("Invalid RoPE shape")
    return apply_rope(x, positions, theta)
