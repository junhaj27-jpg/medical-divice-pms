import pytest
from llm.evaluation.metrics import quality, retrieval
from llm.benchmark.runner import percentile
from llm.training.reward import reward
from backend.app.schemas.contracts import Review
from agents.tools import call_tool
from rag.retrieval import bm25, rrf
from backend.app.services.gpu import estimate_vram, gpu_status


def test_quality_exact():
    assert quality("CAPA test", "CAPA test") == {
        "exact_match": 1.0,
        "precision": 1.0,
        "recall": 1.0,
        "f1": 1.0,
        "rouge_l": 1.0,
    }


def test_partial_and_empty():
    assert quality("a b", "a c")["f1"] == 0.5
    assert quality("", "")["rouge_l"] == 1


def test_ranking():
    result = retrieval(["x", "a", "a", "b"], {"a", "b"}, 3)
    assert result["recall_at_k"] == 1
    assert result["mrr"] == 0.5
    assert 0 <= result["ndcg"] <= 1
    assert retrieval([], set(), 3)["status"] == "SKIPPED"


def test_percentiles():
    assert percentile([1, 2, 3, 4], 50) == 2.5
    assert percentile([], 95) is None


def test_structured_output_and_reward():
    text = Review(document_type="CAPA", summary="검토").model_dump_json()
    assert reward([text], answer=[text]) == [1.0]
    assert reward(["arbitrary long text " * 100]) == [0.0]


def test_allowlisted_tools():
    assert call_tool("validate_udi", {"code": "(01)09506000134352"})["valid_format"]
    assert not call_tool("validate_udi", {"code": "(01)09506000134353"})["valid_format"]
    with pytest.raises(ValueError):
        call_tool("shell", {"command": "whoami"})


def test_bm25_and_rrf():
    scores = bm25("CAPA", ["CAPA report", "unrelated document"])
    assert scores[0] > scores[1]
    assert rrf([["a", "b"], ["b", "a"]]) == ["a", "b"]


def test_gpu_estimation_separate_from_measurements():
    estimate = estimate_vram(500_000_000, 16, 24, 2, 64, 1024, 1)
    assert estimate["estimated"] and estimate["measured_bytes"] is None
    assert estimate["total_bytes"] > estimate["weights_bytes"]
    assert gpu_status()["status"] in ("VERIFIED", "SKIPPED")
