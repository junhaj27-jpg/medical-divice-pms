from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from backend.app.security.auth import identity, admin
from backend.app.repositories.db import db
from backend.app.models.entities import Job
from backend.app.models.v3 import GoldenDataset, GoldenTestCase, RegressionRun
from backend.app.services.job_queue import dispatch
from llm.evaluation.regression import digest

router = APIRouter(prefix="/api/v3", tags=["V3 regression"])


class CaseInput(BaseModel):
    id: str = Field(min_length=1, max_length=128)
    input: str = Field(min_length=1, max_length=8000)
    expected: dict
    allowed_citations: list[str] = Field(default_factory=list)
    critical_fields: list[str] = Field(default_factory=list)


class DatasetInput(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    cases: list[CaseInput] = Field(min_length=1, max_length=1000)


@router.post("/golden", status_code=201)
def register_golden(payload: DatasetInput, user=Depends(identity), s=Depends(db)):
    cases = [c.model_dump() for c in payload.cases]
    if len({c["id"] for c in cases}) != len(cases):
        raise HTTPException(422, "Unique case IDs required")
    row = GoldenDataset(
        owner=user["sub"],
        name=payload.name,
        mode="fixed_heldout",
        digest=digest(cases),
        manifest={"case_count": len(cases), "immutable": True},
    )
    s.add(row)
    s.flush()
    s.add_all(GoldenTestCase(dataset_id=row.id, data=case) for case in cases)
    s.commit()
    return {"id": row.id, "digest": row.digest, "cases": len(cases)}


@router.get("/golden")
def datasets(user=Depends(identity), s=Depends(db)):
    return [
        {"id": r.id, "name": r.name, "digest": r.digest, "manifest": r.manifest}
        for r in s.scalars(select(GoldenDataset).where(GoldenDataset.owner == user["sub"]))
    ]


class RunInput(BaseModel):
    dataset_id: str
    baseline_p95: float | None = Field(default=None, gt=0)
    max_tokens: int = Field(default=128, ge=1, le=512)


@router.post("/regression/run", status_code=202)
def start(payload: RunInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    dataset = s.get(GoldenDataset, payload.dataset_id)
    if not dataset or dataset.owner != user["sub"]:
        raise HTTPException(404, "Golden dataset not found")
    job = Job(owner=user["sub"], kind="regression", config=payload.model_dump())
    s.add(job)
    s.flush()
    row = RegressionRun(owner=user["sub"], dataset_id=dataset.id, job_id=job.id, mode="measured_inference")
    s.add(row)
    s.commit()
    try:
        dispatch(job.id)
    except Exception:
        job.status, job.error = "BLOCKED", "Queue unavailable"
        s.commit()
    return {"id": job.id, "run_id": row.id, "status": job.status}


@router.get("/regression/runs")
def runs(user=Depends(identity), s=Depends(db)):
    return [
        {"id": r.id, "job_id": r.job_id, "dataset_id": r.dataset_id, "summary": r.summary}
        for r in s.scalars(select(RegressionRun).where(RegressionRun.owner == user["sub"]))
    ]
