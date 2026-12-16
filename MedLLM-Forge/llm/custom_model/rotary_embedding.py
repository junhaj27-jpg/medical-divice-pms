import torch


def apply_rope(x, positions, theta=10000.0):
    """Rotate adjacent feature pairs; x is [batch, heads, tokens, head_dim]."""
    inverse = theta ** (-torch.arange(0, x.shape[-1], 2, device=x.device).float() / x.shape[-1])
    angle = positions.float().unsqueeze(-1) * inverse
    cos, sin = angle.cos().to(x.dtype), angle.sin().to(x.dtype)
    even, odd = x[..., 0::2], x[..., 1::2]
    return torch.stack((even * cos - odd * sin, even * sin + odd * cos), dim=-1).flatten(-2)
