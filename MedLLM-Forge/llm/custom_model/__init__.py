from .config import ModelConfig
from .tokenizer import ByteTokenizer

__all__ = ["ModelConfig", "MiniTransformer", "ByteTokenizer"]


def __getattr__(name):
    if name == "MiniTransformer":
        from .model import MiniTransformer

        return MiniTransformer
    raise AttributeError(name)
