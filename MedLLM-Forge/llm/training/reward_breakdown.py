import json
from backend.app.schemas.contracts import Review


def breakdown(text, expected, evidence, expected_tools=(), actual_tools=()):
    scores = {
        "schema": 0.0,
        "fields": 0.0,
        "citations": 0.0,
        "evidence": 0.0,
        "conciseness": 0.0,
        "abstention": 0.0,
        "tools": 0.0,
    }
    try:
        value = json.loads(text)
        Review.model_validate(value)
    except (ValueError, TypeError):
        return {"scores": scores, "total": 0.0, "valid": False}
    scores["schema"] = 1.0
    keys = ["document_type", "summary", "issues"]
    scores["fields"] = sum(value.get(key) == expected.get(key) for key in keys) / len(keys)
    scores["citations"] = float(set(value.get("references", [])) == set(expected.get("references", [])))
    issues = value.get("issues", [])
    scores["evidence"] = float(
        all(
            i.get("evidence") and i["evidence"] in evidence.get(str(i.get("source_page")), "") for i in issues
        )
        and bool(issues) == bool(expected.get("issues", []))
    )
    scores["conciseness"] = float(len(text) <= max(256, len(json.dumps(expected, ensure_ascii=False)) * 2))
    scores["abstention"] = float(value.get("status") == expected.get("status"))
    scores["tools"] = float(list(expected_tools) == list(actual_tools))
    return {
        "scores": scores,
        "total": sum(scores.values()) / len(scores),
        "valid": True,
        "evaluation_mode": "deterministic_ground_truth",
        "length_bonus": False,
    }


def reward_hacking_flags(training_reward, heldout_quality):
    return (
        ["Reward/held-out divergence; human review required"]
        if training_reward > 0.9 and heldout_quality < 0.5
        else []
    )
