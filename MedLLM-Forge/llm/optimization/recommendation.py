from llm.optimization.memory_estimator import estimate_memory


def recommend(shape, hardware):
    if not hardware["devices"]:
        return {
            "status": "SKIPPED",
            "mode": "estimated",
            "reason": "No supported CUDA GPU",
            "recommendations": [],
        }
    free = min(d["free_bytes"] for d in hardware["devices"])
    choices = []
    for context in [512, 1024, 2048, 4096]:
        if context > shape.context_length:
            continue
        estimate = estimate_memory(shape, context, 1)
        if estimate["total_bytes_per_gpu"] < free * 0.7:
            choices.append(
                {
                    "max_model_len": context,
                    "max_num_seqs": 1,
                    "dtype": "bfloat16" if all(d["bf16"] for d in hardware["devices"]) else "half",
                    "gpu_memory_utilization": 0.7,
                    "estimate": estimate,
                }
            )
    return {
        "status": "IMPLEMENTED",
        "mode": "estimated",
        "recommendations": choices,
        "reason": "Unmeasured estimates; kernel, artifact and runtime validation required before use",
    }
