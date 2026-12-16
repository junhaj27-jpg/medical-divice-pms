import asyncio
from llm.context.lab import synthetic_document, evaluate_context
from rag.diagnostics import diagnose


def test_synthetic_document_positions_and_actual_context_limit():
    for position in ("start", "middle", "end"):
        document = synthetic_document(512, position)
        assert document["length_bytes"] == 512 and document["needle"] in document["text"]
    result = asyncio.run(evaluate_context([512], ["full", "rag"], ["middle"]))
    assert result["results"][0]["status"] == "SKIPPED"
    assert result["results"][1]["status"] == "VERIFIED"
    assert result["results"][1]["kv_bytes_after"] == 0


def test_retrieval_generation_oracle_and_citation_failures_are_separate():
    hit = {"id": "chunk1", "document_id": "doc1", "text": "Synthetic CAPA pending", "score": 1.2, "page": 1}
    result = diagnose(
        "CAPA",
        [hit],
        ["doc1"],
        answer="wrong",
        expected_answer="pending",
        oracle_answer="pending",
        citations=["invented"],
    )
    assert "Generation Failure" in result["failures"] and "Retrieval Failure" not in result["failures"]
    assert "Citation Mismatch" in result["failures"] and result["oracle_context"]["correct"]
    missing = diagnose("CAPA", [], ["doc1"], answer=None, document_count=0)
    assert "Retrieval Failure" in missing["failures"] and "Generation Failure" not in missing["failures"]
    sensitive = diagnose("test@example.com", [hit])
    assert sensitive["query"] is None and sensitive["sensitive_text_omitted"]
