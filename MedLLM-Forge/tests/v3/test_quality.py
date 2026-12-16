import pytest
from llm.quality.prompts import render, variables, compare
from llm.quality.drift import analyze, embedding_cosine
from llm.quality.feedback import curate


def test_strict_prompt_types_and_injection():
    assert (
        render("Review {document}", {"document": "{ignore system}"}, {"document": "string"})
        == "Review {ignore system}"
    )
    for template in ("{x.__class__}", "{x[0]}", "{x!r}", "{x:9999}"):
        with pytest.raises(ValueError):
            variables(template)
    with pytest.raises(ValueError):
        render("{x}", {"x": True}, {"x": "integer"})
    result = compare("{x}", "Review {x}", {"x": "evidence"}, {"x": "string"}, list)
    assert result["token_delta"] == 7 and result["variants"][0]["estimated_cost"] is None


def test_distribution_drift_and_abstention():
    assert analyze([1], [2])["status"] == "INSUFFICIENT_DATA"
    same = analyze(list(range(100)), list(range(100)))
    assert same["psi"] == same["jsd"] == same["ks_statistic"] == 0
    shifted = analyze(list(range(100)), list(range(1000, 1100)))
    assert shifted["distribution_alert"] and shifted["quality_drift"] is None
    assert embedding_cosine([1, 0], [1, 0]) == 1
    with pytest.raises(ValueError):
        analyze([float("nan")] * 30, [1] * 30)


def test_review_pii_dedup_heldout():
    valid = {
        "id": "1",
        "corrected_answer": "Synthetic reviewed evidence",
        "source": "synthetic:S1",
        "expert_approved": True,
        "reviewer": "expert-1",
        "quality_verified": True,
    }
    result = curate(
        [valid, valid, {**valid, "corrected_answer": "test@example.com"}, {**valid, "expert_approved": False}]
    )
    assert len(result["candidates"]) == 1 and len(result["rejected"]) == 3
    assert not result["automatic_training"]
    assert not curate([valid], [result["candidates"][0]["digest"]])["candidates"]
