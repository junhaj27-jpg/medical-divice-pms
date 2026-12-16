import math
import torch


@torch.inference_mode()
def evaluate(model, input_ids, attention_mask=None):
    loss = model(input_ids, attention_mask=attention_mask, labels=input_ids).loss.item()
    return {
        "loss": loss,
        "perplexity": math.exp(loss),
        "mode": "measured",
        "scope": "provided evaluation tokens; not a clinical capability score",
    }
