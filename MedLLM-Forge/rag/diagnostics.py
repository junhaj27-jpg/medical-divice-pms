import hashlib
from backend.app.services.data import PII

CATEGORIES = (
    "Document Not Found",
    "OCR Extraction Error",
    "Incorrect Chunking",
    "Embedding Mismatch",
    "Retrieval Failure",
    "Reranking Failure",
    "Context Truncation",
    "Generation Failure",
    "Citation Mismatch",
    "Unsupported Claim",
)


def diagnose(
    query,
    hits,
    expected_document_ids=(),
    answer=None,
    citations=(),
    expected_answer=None,
    oracle_answer=None,
    context_limit=None,
    extraction_error=False,
    chunking_error=False,
    embedding_mismatch=False,
    reranking_error=False,
    document_count=None,
):
    failures = []
    if document_count == 0:
        failures.append("Document Not Found")
    for condition, category in (
        (extraction_error, "OCR Extraction Error"),
        (chunking_error, "Incorrect Chunking"),
        (embedding_mismatch, "Embedding Mismatch"),
        (reranking_error, "Reranking Failure"),
    ):
        if condition:
            failures.append(category)
    retrieved = {row["document_id"] for row in hits}
    if not hits or (expected_document_ids and not retrieved.intersection(expected_document_ids)):
        failures.append("Retrieval Failure")
    context = "\n".join(row["text"] for row in hits)
    truncated = context_limit is not None and len(context.encode()) > context_limit
    if truncated:
        failures.append("Context Truncation")
    valid_citations = bool(hits) and all(
        value in retrieved or value in {h["id"] for h in hits} for value in citations
    )
    if citations and not valid_citations:
        failures.append("Citation Mismatch")
    if answer is not None and expected_answer is not None and expected_answer not in answer:
        failures.append("Generation Failure")
    # This is an exact-evidence heuristic, not a hallucination detector.
    unsupported = answer is not None and bool(answer.strip()) and not hits
    if unsupported:
        failures.append("Unsupported Claim")
    sensitive = bool(PII.search(query) or (answer and PII.search(answer)) or PII.search(context))
    evidence = [
        {
            "document_id": row["document_id"],
            "chunk_id": row["id"],
            "retrieval_score": row["score"],
            "reranking_score": None,
            "page": row.get("page"),
        }
        for row in hits
    ]
    return {
        "status": "VERIFIED",
        "failures": failures,
        "query": None if sensitive else query,
        "query_sha256": None if sensitive else hashlib.sha256(query.encode()).hexdigest(),
        "retrieved": evidence,
        "selected_context": None
        if sensitive
        else context.encode()[:context_limit].decode("utf-8", errors="ignore")
        if context_limit
        else context,
        "answer": None if sensitive else answer,
        "citation_valid": valid_citations if citations else None,
        "oracle_context": {
            "provided": oracle_answer is not None,
            "correct": expected_answer in oracle_answer
            if expected_answer is not None and oracle_answer is not None
            else None,
            "retrieval_answer_correct": expected_answer in answer
            if expected_answer is not None and answer is not None
            else None,
        },
        "sensitive_text_omitted": sensitive,
        "unobserved_stages": ["OCR", "embedding", "reranking"],
        "limitations": "Only observed failures and supplied provenance; BM25 has no embedding/reranker scores. Unsupported-claim detection is a limited evidence-presence heuristic.",
    }
