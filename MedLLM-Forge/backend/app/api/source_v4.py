from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select
from backend.app.security.auth import identity, admin
from backend.app.repositories.db import db
from backend.app.models.entities import Job
from backend.app.models.v4 import SourceRepository, SourceSymbol, SourceDependency
from backend.app.api.v3 import dispatch_committed

router = APIRouter(prefix="/api/v1", tags=["V4 source and fault research"])


class SourceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target: Literal["mini_transformer", "custom_engine", "backend", "transformers", "peft", "trl", "vllm"] = "mini_transformer"
    max_files: int = Field(default=50, ge=1, le=200)


@router.post("/source/analyze", status_code=202)
def source(payload: SourceInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    job = Job(owner=user["sub"], kind="source_analysis", config=payload.model_dump())
    s.add(job)
    s.flush()
    return dispatch_committed(s, job)


def owned_source(s, identifier, user):
    row = s.get(SourceRepository, identifier)
    if not row or row.owner != user["sub"]:
        raise HTTPException(404, "Source analysis not found")
    symbols = [
        r.data for r in s.scalars(select(SourceSymbol).where(SourceSymbol.repository_id == identifier))
    ]
    dependencies = [
        r.data
        for r in s.scalars(select(SourceDependency).where(SourceDependency.repository_id == identifier))
    ]
    return {
        **row.manifest,
        "symbols": symbols,
        "dependencies": dependencies,
        "target": row.target,
        "version": row.revision,
    }


@router.get("/source/graph")
def graph(repository_id: str, user=Depends(identity), s=Depends(db)):
    from llm.research.source_analyzer import mermaid

    result = owned_source(s, repository_id, user)
    return {
        "repository_id": repository_id,
        "mermaid": mermaid(result),
        "dynamic_calls": "inferred, not observed execution",
    }


class SourceQuestion(BaseModel):
    repository_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    question: str = Field(min_length=1, max_length=2000)


@router.post("/source/query")
def question(payload: SourceQuestion, user=Depends(identity), s=Depends(db)):
    from llm.research.source_analyzer import answer_question

    return answer_question(owned_source(s, payload.repository_id, user), payload.question)


@router.post("/fault/run", status_code=202)
def fault(user=Depends(identity), s=Depends(db)):
    admin(user)
    job = Job(owner=user["sub"], kind="fault_lab", config={"scope": "isolated_local_only"})
    s.add(job)
    s.flush()
    return dispatch_committed(s, job)


@router.get("/source/improvement")
def improvement(user=Depends(identity)):
    from pathlib import Path
    import json

    admin(user)
    path = Path("research/open_source/benchmarks/timeout-validation.json")
    if not path.is_file():
        return {"status": "NOT_RUN", "submitted": False}
    return {
        "status": "VERIFIED",
        "local_research": json.loads(path.read_text(encoding="utf-8")),
        "patch": Path("research/open_source/patches/streamer-timeout-validation.patch").read_text(
            encoding="utf-8"
        ),
        "external_submission": False,
    }
