from backend.app.services.data import PII
import json


def review_document(extraction):
    """Source-preserving review packet, not invented semantic field extraction."""
    return {
        "document_type": "unclassified",
        "summary": "Expert classification required",
        "sources": [{**s.model_dump(), "text": PII.sub("[REDACTED]", s.text)} for s in extraction.sources],
        "tables": json.loads(PII.sub("[REDACTED]", json.dumps(extraction.tables, ensure_ascii=False))),
        "review_required": True,
        "status": "pending_review",
    }
