from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class ModelConfig:
    vocab_size: int = 259
    hidden_size: int = 64
    num_layers: int = 2
    num_heads: int = 4
    num_kv_heads: int = 2
    intermediate_size: int = 176
    max_sequence_length: int = 128
    rope_theta: float = 10000.0
    rms_eps: float = 1e-6
    attention_backend: str = "manual"

    def __post_init__(self):
        if any(
            v <= 0
            for v in (
                self.vocab_size,
                self.hidden_size,
                self.num_layers,
                self.num_heads,
                self.num_kv_heads,
                self.intermediate_size,
                self.max_sequence_length,
            )
        ):
            raise ValueError("Model dimensions must be positive")
        if self.hidden_size % self.num_heads or self.num_heads % self.num_kv_heads:
            raise ValueError("Hidden/head and query/KV head divisibility required")
        if self.head_dim % 2 or self.rope_theta <= 0 or self.rms_eps <= 0:
            raise ValueError("RoPE requires even head dimension and positive constants")
        if self.attention_backend not in ("manual", "sdpa"):
            raise ValueError("Unknown attention backend")

    @property
    def head_dim(self):
        return self.hidden_size // self.num_heads

    def to_dict(self):
        return asdict(self)

    @classmethod
    def preset(cls, name="tiny", **overrides):
        presets = {
            "tiny": {},
            "small": dict(
                hidden_size=256,
                num_layers=6,
                num_heads=8,
                num_kv_heads=4,
                intermediate_size=688,
                max_sequence_length=512,
            ),
            "medium": dict(
                hidden_size=512,
                num_layers=8,
                num_heads=8,
                num_kv_heads=4,
                intermediate_size=1376,
                max_sequence_length=1024,
            ),
        }
        if name not in presets:
            raise ValueError("Unknown preset")
        return cls(**(presets[name] | overrides))
