import torch
from llm.custom_model import MiniTransformer, ModelConfig
from llm.custom_model.kv_cache import KVCache
from llm.custom_model.random_state import isolated_cpu_rng


class ModelRunner:
    def __init__(self, model):
        self.model = model.eval()

    @classmethod
    def load(cls, checkpoint=None, seed=7):
        if checkpoint:
            from llm.custom_model.checkpoint import load_checkpoint

            model, _ = load_checkpoint(checkpoint)
        else:
            with isolated_cpu_rng(seed):
                model = MiniTransformer(ModelConfig())
        return cls(model)

    @torch.inference_mode()
    def run(self, requests, caches):
        past = [caches.get(r.identifier) for r in requests]
        ids = [r.input_ids if p is None else [r.output_ids[-1]] for r, p in zip(requests, past)]
        tensor = torch.tensor(ids, device=next(self.model.parameters()).device)
        combined = None
        if past[0] is not None:
            combined = KVCache(
                tuple(
                    (
                        torch.cat([p.layers[i][0] for p in past], 0),
                        torch.cat([p.layers[i][1] for p in past], 0),
                    )
                    for i in range(len(past[0].layers))
                ),
                torch.cat([p.attention_mask for p in past], 0),
                past[0].signature,
            )
        output = self.model(tensor, cache=combined, use_cache=True)
        # Each request owns separate backing storage, including after a batched pass.
        result = []
        for index in range(len(requests)):
            cache = KVCache(
                tuple(
                    (k[index : index + 1].clone(), v[index : index + 1].clone())
                    for k, v in output.cache.layers
                ),
                output.cache.attention_mask[index : index + 1].clone(),
                output.cache.signature,
            )
            result.append((output.logits[index, -1].clone(), cache))
        return result
