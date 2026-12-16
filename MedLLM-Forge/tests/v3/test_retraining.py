import pytest
from llm.training.retraining import run_pipeline


def test_real_tiny_pipeline_and_no_automatic_cutover(tmp_path):
    rows = [
        {
            "id": str(i),
            "corrected_answer": f"Synthetic evidence item {i} requires review.",
            "source": f"synthetic:S{i}",
            "source_group": f"doc-{i}",
            "expert_approved": True,
            "reviewer": "expert",
            "quality_verified": True,
        }
        for i in range(5)
    ]
    cases = [
        {
            "id": "fixed-golden",
            "input": "Return JSON review decision.",
            "expected": {"decision": "review"},
            "critical_fields": ["decision"],
        }
    ]
    with pytest.raises(ValueError):
        run_pipeline([{**r, "expert_approved": False} for r in rows], cases, tmp_path / "rejected")
    result = run_pipeline(rows, cases, tmp_path / "candidate", steps=2)
    assert result["split_counts"] == {"train": 3, "validation": 1, "test": 1}
    assert result["approval_required"] and not result["deployment_performed"]
    assert result["candidate_status"] == "BLOCKED"
    assert (tmp_path / "candidate" / "candidate.pt").exists()
