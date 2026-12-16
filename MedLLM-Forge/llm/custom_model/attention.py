import math
import torch
from torch import nn
from torch.nn import functional as F
from .rotary_embedding import apply_rope


class CausalAttention(nn.Module):
    def __init__(self, config):
        super().__init__()
        self.config = config
        self.q = nn.Linear(config.hidden_size, config.num_heads * config.head_dim, bias=False)
        self.k = nn.Linear(config.hidden_size, config.num_kv_heads * config.head_dim, bias=False)
        self.v = nn.Linear(config.hidden_size, config.num_kv_heads * config.head_dim, bias=False)
        self.out = nn.Linear(config.hidden_size, config.hidden_size, bias=False)

    def forward(self, x, mask, past=None, return_attention=False, adapter_weights=None):
        c = self.config
        batch, length, _ = x.shape
        offset = 0 if past is None else past[0].shape[-2]
        positions = torch.arange(offset, offset + length, device=x.device)

        adapter_weights = adapter_weights or {}

        def heads(projection, count, name):
            projected = F.linear(x, adapter_weights[name]) if name in adapter_weights else projection(x)
            return projected.view(batch, length, count, c.head_dim).transpose(1, 2)

        q = apply_rope(heads(self.q, c.num_heads, "q"), positions, c.rope_theta)
        k = apply_rope(heads(self.k, c.num_kv_heads, "k"), positions, c.rope_theta)
        v = heads(self.v, c.num_kv_heads, "v")
        if past is not None:
            k, v = torch.cat((past[0], k), -2), torch.cat((past[1], v), -2)
        cache = (k, v)
        repeats = c.num_heads // c.num_kv_heads
        k, v = k.repeat_interleave(repeats, 1), v.repeat_interleave(repeats, 1)
        allowed = torch.arange(k.shape[-2], device=x.device)[None, :] <= positions[:, None]
        allowed = allowed[None, None] & mask[:, None, None, :].bool()
        weights = None
        if c.attention_backend == "sdpa" and not return_attention:
            output = F.scaled_dot_product_attention(q, k, v, attn_mask=allowed, dropout_p=0.0)
        else:
            scores = (q @ k.transpose(-2, -1)) / math.sqrt(c.head_dim)
            weights = torch.nan_to_num(scores.masked_fill(~allowed, float("-inf")).softmax(-1))
            output = weights @ v
        output = output.transpose(1, 2).contiguous().view(batch, length, c.hidden_size)
        return self.out(output), cache, weights if return_attention else None
