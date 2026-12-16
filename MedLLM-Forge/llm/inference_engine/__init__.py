from .request import GenerationOptions

__all__ = ["CustomInferenceEngine", "GenerationOptions"]


def __getattr__(name):
    if name == "CustomInferenceEngine":
        from .engine import CustomInferenceEngine

        return CustomInferenceEngine
    raise AttributeError(name)
