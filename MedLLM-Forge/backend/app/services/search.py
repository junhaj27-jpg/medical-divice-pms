from sqlalchemy import select
from backend.app.models.entities import Chunk, Document
from rag.retrieval import bm25
from backend.app.services.tracing import traced


@traced("rag.retrieval")
def search(session, owner, query, top_k):
    rows = session.execute(select(Chunk).join(Document).where(Document.owner == owner)).scalars().all()
    scores = bm25(query, [r.text for r in rows])
    ordered = sorted(zip(rows, scores), key=lambda x: x[1], reverse=True)
    return [
        {
            "id": r.id,
            "document_id": r.document_id,
            "page": r.page,
            "text": r.text,
            "score": score,
            "retrieval": "BM25",
        }
        for r, score in ordered[:top_k]
        if score > 0
    ]
