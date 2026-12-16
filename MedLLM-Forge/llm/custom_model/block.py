from torch import nn
from .attention import CausalAttention
from .feedforward import SwiGLU
from .normalization import RMSNorm


class TransformerBlock(nn.Module):
    def __init__(self, config):
        super().__init__()
        self.attention_norm = RMSNorm(config.hidden_size, config.rms_eps)
        self.ffn_norm = RMSNorm(config.hidden_size, config.rms_eps)
        self.attention = CausalAttention(config)
        self.ffn = SwiGLU(config)

    def forward(self, x, mask, past=None, return_attention=False, adapter_weights=None):
        update, cache, weights = self.attention(
            self.attention_norm(x), mask, past, return_attention, adapter_weights
        )
        x = x + update
        return x + self.ffn(self.ffn_norm(x)), cache, weights
