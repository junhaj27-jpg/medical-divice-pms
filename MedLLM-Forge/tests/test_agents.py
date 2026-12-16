import pytest


def test_evidence_workflow():
    pytest.importorskip("langgraph")
    from agents.workflow import run_workflow

    result = run_workflow("CAPA", [])
    assert len(result["trace"]) == 8
    assert result["report"]["status"] == "insufficient_evidence"
    assert result["report"]["review_required"]
    assert result["trace"][-1]["status"] == "SKIPPED"
