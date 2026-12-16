import json
from backend.app.schemas.contracts import Review


def reward(completions, answer=None, **kwargs):
    rewards = []
    for i, item in enumerate(completions):
        text = item[0]["content"] if isinstance(item, list) else item
        try:
            value = json.loads(text)
            Review.model_validate(value)
            expected = json.loads(answer[i]) if answer else None
            # No length bonus. Source claims get credit only against provided ground truth.
            score = 0.2
            if expected:
                score += 0.3 * float(value.get("document_type") == expected.get("document_type"))
                score += 0.3 * float(value.get("references", []) == expected.get("references", []))
                score += 0.2 * float(value.get("status") == expected.get("status"))
            rewards.append(score)
        except (ValueError, TypeError):
            rewards.append(0.0)
    return rewards
