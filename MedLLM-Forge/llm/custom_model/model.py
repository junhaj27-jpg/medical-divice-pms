from dataclasses import dataclass
import uuid
import torch
from torch import nn
from torch.nn import functional as F
from .config import ModelConfig
from .embedding import TokenEmbedding
from .block import TransformerBlock
from .normalization import RMSNorm
from .kv_cache import KVCache


@dataclass
class ModelOutput:
    logits: torch.Tensor
    loss: torch.Tensor | None
    cache: KVCache | None
    attentions: tuple


class MiniTransformer(nn.Module):
    def __init__(self, config=None):
        super().__init__()
        self.config = config or ModelConfig()
        self.cache_namespace = uuid.uuid4().hex
        self.training_steps = 0
        self.embedding = TokenEmbedding(self.config)
        self.blocks = nn.ModuleList(TransformerBlock(self.config) for _ in range(self.config.num_layers))
        self.norm = RMSNorm(self.config.hidden_size, self.config.rms_eps)
        self.head = nn.Linear(self.config.hidden_size, self.config.vocab_size, bias=False)
        self.head.weight = self.embedding.weight
        self.apply(self._initialize)

    @staticmethod
    def _initialize(module):
        if isinstance(module, (nn.Linear, nn.Embedding)):
            nn.init.normal_(module.weight, std=0.02)

    def forward(
        self,
        input_ids,
        attention_mask=None,
        labels=None,
        cache=None,
        use_cache=False,
        return_attention=False,
        adapter_weights=None,
        adapter_id=None,
    ):
        if input_ids.ndim != 2 or input_ids.shape[1] < 1:
            raise ValueError("Expected nonempty [batch, tokens] input")
        signature = self.cache_namespace + ":" + (adapter_id or "base")
        if cache and cache.signature != signature:
            raise ValueError("KV cache belongs to a different model or adapter")
        offset = cache.length if cache else 0
        if offset + input_ids.shape[1] > self.config.max_sequence_length:
            raise ValueError("Context length exceeded")
        mask = (
            torch.ones_like(input_ids, dtype=torch.bool) if attention_mask is None else attention_mask.bool()
        )
        if mask.shape != input_ids.shape:
            raise ValueError("Mask must describe current input tokens")
        if cache:
            if len(cache.layers) != len(self.blocks) or cache.attention_mask.shape[0] != input_ids.shape[0]:
                raise ValueError("Incompatible cache")
            mask = torch.cat((cache.attention_mask, mask), -1)
        x, layers, attentions = self.embedding(input_ids), [], []
        for index, block in enumerate(self.blocks):
            overrides = {
                name.split(".")[-2]: weight
                for name, weight in (adapter_weights or {}).items()
                if name.startswith(f"blocks.{index}.attention.")
            }
            x, pair, weights = block(
                x, mask, cache.layers[index] if cache else None, return_attention, overrides
            )
            layers.append(pair)
            if return_attention:
                attentions.append(weights)
        logits = self.head(self.norm(x))
        loss = None
        if labels is not None:
            if cache or labels.shape != input_ids.shape or input_ids.shape[1] < 2:
                raise ValueError("Training requires matching full sequence labels of length >= 2")
            shifted = labels[:, 1:].clone().masked_fill(~mask[:, 1:], -100)
            if not (shifted != -100).any():
                raise ValueError("No supervised target tokens")
            loss = F.cross_entropy(logits[:, :-1].reshape(-1, logits.shape[-1]), shifted.reshape(-1))
        return ModelOutput(
            logits, loss, KVCache(tuple(layers), mask, signature) if use_cache else None, tuple(attentions)
        )

    def inspect(self):
        return {
            "config": self.config.to_dict(),
            "parameters": sum(p.numel() for p in self.parameters()),
            "layers": [
                {"name": name, "parameters": sum(p.numel() for p in block.parameters())}
                for name, block in self.named_children()
            ],
            "weight_tying": True,
            "trained": self.training_steps > 0,
            "training_steps": self.training_steps,
            "pretrained": False,
        }
