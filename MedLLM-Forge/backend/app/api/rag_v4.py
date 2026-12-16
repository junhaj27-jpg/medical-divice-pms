import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select, func
from backend.app.security.auth import identity
from backend.app.repositories.db import db
from backend.app.models.entities import Document, Chunk
from backend.app.models.v4 import RAGDiagnostic
from backend.app.services.search import search
from backend.app.services.inference_v4 import custom_engine
from rag.diagnostics import diagnose

router = APIRouter(prefix="/api/v1/rag", tags=["V4 RAG diagnostics"])


class DiagnosticInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=8000)
    expected_document_ids: list[str] = Field(default_factory=list, max_length=8)
    expected_answer: str | None = Field(default=None, max_length=1000)
    answer: str | None = Field(default=None, max_length=16000)
    citations: list[str] = Field(default_factory=list, max_length=32)
    run_generation: bool = False
    context_limit: int = Field(default=64, ge=1, le=80)


@router.post("/diagnose")
async def diagnostic(payload: DiagnosticInput, user=Depends(identity), s=Depends(db)):
    for identifier in payload.expected_document_ids:
        row = s.get(Document, identifier)
        if not row or row.owner != user["sub"]:
            raise HTTPException(404, "Expected source document not found")
    hits = search(s, user["sub"], payload.query, 5)
    answer, oracle_answer, generation_status = payload.answer, None, "NOT_RUN"
    if payload.run_generation:
        if not custom_engine.runner:
            raise HTTPException(503, "Load the local custom engine before oracle generation")
        from llm.inference_engine import GenerationOptions

        async def generate(context):
            text = context.encode()[: payload.context_limit].decode("utf-8", errors="ignore")
            query = payload.query.encode()[:20].decode("utf-8", errors="ignore")
            return await custom_engine.generate(
                user["sub"], "Evidence: " + text + " Q:" + query, GenerationOptions(max_new_tokens=8)
            )

        actual = await generate(" ".join(h["text"] for h in hits))
        answer, generation_status = actual["text"], actual["state"]
        if payload.expected_document_ids:
            oracle = s.scalars(
                select(Chunk).where(Chunk.document_id.in_(payload.expected_document_ids))
            ).all()
            reference = await generate(" ".join(c.text for c in oracle))
            oracle_answer = reference["text"]
    count = s.scalar(select(func.count()).select_from(Document).where(Document.owner == user["sub"]))
    result = diagnose(
        payload.query,
        hits,
        payload.expected_document_ids,
        answer,
        payload.citations,
        payload.expected_answer,
        oracle_answer,
        payload.context_limit,
        document_count=count,
    )
    request_id = uuid.uuid4().hex
    result.update(
        request_id=request_id,
        model_version=custom_engine.model_revision,
        prompt_version="inline:v4-rag-1",
        generation_status=generation_status,
        answer_provenance="actual_custom_generation"
        if payload.run_generation
        else "caller_supplied_or_absent",
    )
    row = RAGDiagnostic(
        owner=user["sub"], request_id=request_id, data=result, mode="observed_or_supplied_stages"
    )
    s.add(row)
    s.commit()
    return result
