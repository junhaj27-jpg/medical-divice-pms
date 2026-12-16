import math
import time
import torch


def sample(logits, temperature, top_k, top_p, generator):
    if temperature == 0:
        return logits.argmax(-1, keepdim=True)
    scores = logits.float() / temperature
    if top_k:
        threshold = scores.topk(min(top_k, scores.shape[-1])).values[..., -1:]
        scores = scores.masked_fill(scores < threshold, float("-inf"))
    ordered, indices = scores.sort(descending=True)
    cumulative = ordered.softmax(-1).cumsum(-1)
    # Keep the first token crossing the probability threshold.
    remove = cumulative - ordered.softmax(-1) >= top_p
    ordered = ordered.masked_fill(remove, float("-inf"))
    picked = torch.multinomial(ordered.softmax(-1), 1, generator=generator)
    return indices.gather(-1, picked)


@torch.inference_mode()
def generate(
    model,
    input_ids,
    max_new_tokens=32,
    temperature=0.0,
    top_k=0,
    top_p=1.0,
    seed=0,
    eos_id=2,
    use_cache=True,
    timeout_seconds=30,
    cancelled=None,
):
    """Single-request token iterator. Callers own cancellation and KV state."""
    if input_ids.ndim != 2 or input_ids.shape[0] != 1 or not input_ids.shape[1]:
        raise ValueError("Generation expects one nonempty prompt")
    if (
        not math.isfinite(temperature)
        or temperature < 0
        or not 0 < top_p <= 1
        or top_k < 0
        or max_new_tokens < 0
        or not math.isfinite(timeout_seconds)
        or timeout_seconds <= 0
    ):
        raise ValueError("Invalid generation limits")
    if input_ids.shape[1] + max_new_tokens > model.config.max_sequence_length:
        raise ValueError("Generation exceeds context")
    generator = torch.Generator(device=input_ids.device).manual_seed(seed)
    sequence, current, cache = input_ids, input_ids, None
    deadline = time.monotonic() + timeout_seconds
    for _ in range(max_new_tokens):
        if cancelled and cancelled():
            return
        if time.monotonic() >= deadline:
            raise TimeoutError("Generation deadline exceeded")
        result = model(current, cache=cache, use_cache=use_cache)
        token = sample(result.logits[:, -1], temperature, top_k, top_p, generator)
        value = token.item()
        yield value
        if value == eos_id:
            return
        sequence = torch.cat((sequence, token), -1)
        cache = result.cache
        current = token if use_cache else sequence
