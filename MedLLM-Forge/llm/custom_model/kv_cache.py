from dataclasses import dataclass
import torch


@dataclass(frozen=True)
class KVCache:
    """Returned to the caller, never stored globally or shared between requests."""

    layers: tuple[tuple[torch.Tensor, torch.Tensor], ...]
    attention_mask: torch.Tensor
    signature: str

    @property
    def length(self):
        return self.attention_mask.shape[-1]

    @property
    def bytes(self):
        return sum(x.numel() * x.element_size() for pair in self.layers for x in pair)
