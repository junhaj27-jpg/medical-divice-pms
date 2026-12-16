def generate_workload(count=6, scenarios=("A", "B", "C", "F"), context_limit=128):
    if not 1 <= count <= 1000 or not scenarios or any(s not in "ABCDEF" or len(s) != 1 for s in scenarios):
        raise ValueError("Use 1..1000 synthetic requests and known scenarios A..F")
    result = []
    for index in range(count):
        scenario = scenarios[index % len(scenarios)]
        if scenario == "A":
            prompt, output = "Synthetic CAPA status?", 4
        elif scenario in ("B", "C"):
            output = 8 if scenario == "B" else min(32, context_limit // 3)
            budget = context_limit - output - 2
            prompt = ("Synthetic CAPA evidence requires review. " * (budget // 40 + 1))[:budget]
        elif scenario == "D":
            prompt, output = "Find synthetic CAPA evidence", 4
        elif scenario == "E":
            prompt, output = "Inspect local model status", 4
        else:
            prompt, output = "Synthetic concurrent streaming review", 8
        result.append(
            {
                "id": f"synthetic-{index}",
                "scenario": scenario,
                "prompt": prompt,
                "max_new_tokens": output,
                "source": "synthetic",
                "approved_deidentified": False,
            }
        )
    return result
