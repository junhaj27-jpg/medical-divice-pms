from llm.custom_model.generation import sample


def sample_token(logits, options, generator):
    probabilities = logits.float().softmax(-1)
    count = min(options.candidate_count, len(probabilities))
    values, indices = probabilities.topk(count)
    token = sample(logits.unsqueeze(0), options.temperature, options.top_k, options.top_p, generator).item()
    probability = probabilities[token].item()
    return token, {
        "probability": probability,
        "log_probability": probabilities[token].log().item(),
        "probability_scope": "raw model softmax before temperature/top-k/top-p filtering",
        "candidates": [{"token_id": i, "probability": p} for i, p in zip(indices.tolist(), values.tolist())],
    }
