import json
from pathlib import Path
from llm.training.reward_breakdown import breakdown


def make_reward(log_path):
    path = Path(log_path)

    def verified_reward(completions, answer, evidence_json=None, **kwargs):
        results = []
        for index, item in enumerate(completions):
            text = item[0]["content"] if isinstance(item, list) else item
            expected = json.loads(answer[index])
            evidence = json.loads(evidence_json[index]) if evidence_json else {}
            result = breakdown(text, expected, evidence)
            results.append(result["total"])
            with path.open("a", encoding="utf-8") as file:
                # Store scores only, never prompts, completions or source text.
                file.write(json.dumps(result) + "\n")
        return results

    return verified_reward
