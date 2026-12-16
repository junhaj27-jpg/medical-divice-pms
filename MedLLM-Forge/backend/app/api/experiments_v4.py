from typing import Literal
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select
from backend.app.security.auth import identity, admin
from backend.app.repositories.db import db
from backend.app.models.entities import Job
from backend.app.models.v4 import ExperimentManifest, TechnicalReport
from backend.app.api.v3 import dispatch_committed

router = APIRouter(prefix="/api/v1", tags=["V4 experiments and reports"])


def owned(session, cls, identifier, user):
    row = session.get(cls, identifier)
    if not row or row.owner != user["sub"]:
        raise HTTPException(404, "Record not found")
    return row


class ExperimentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation: Literal[
        "engine_benchmark",
        "compression",
        "context",
        "hybrid",
        "memory",
        "replay",
        "source",
        "fault",
        "training_tiny",
    ] = "engine_benchmark"
    config: dict = Field(default_factory=dict)


@router.post("/experiments/run", status_code=202)
def run(payload: ExperimentInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    from llm.experiments.runner import validate_config

    try:
        validate_config(payload.operation, payload.config)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    job = Job(owner=user["sub"], kind="experiment", config=payload.model_dump())
    s.add(job)
    s.flush()
    return dispatch_committed(s, job)


@router.get("/experiments")
def list_experiments(user=Depends(identity), s=Depends(db)):
    return [
        {"id": r.id, "job_id": r.job_id, "manifest": r.data.get("manifest"), "status": r.data.get("status")}
        for r in s.scalars(
            select(ExperimentManifest)
            .where(ExperimentManifest.owner == user["sub"])
            .order_by(ExperimentManifest.created_at.desc())
            .limit(100)
        )
    ]


class ReproduceInput(BaseModel):
    experiment_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    allow_changed_source: bool = False


@router.post("/experiments/reproduce", status_code=202)
def reproduce(payload: ReproduceInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    owned(s, ExperimentManifest, payload.experiment_id, user)
    job = Job(owner=user["sub"], kind="experiment_reproduce", config=payload.model_dump())
    s.add(job)
    s.flush()
    return dispatch_committed(s, job)


@router.get("/experiments/compare")
def compare(left: str, right: str, user=Depends(identity), s=Depends(db)):
    a = owned(s, ExperimentManifest, left, user).data
    b = owned(s, ExperimentManifest, right, user).data
    fields = (
        "source_tree_sha256",
        "hardware_fingerprint",
        "dataset_hash",
        "model_revision",
        "tokenizer_revision",
        "generation_config",
        "operation",
        "config",
    )
    differences = [field for field in fields if a["manifest"].get(field) != b["manifest"].get(field)]
    table = [
        {"metric": field, "left": a.get("metrics", {}).get(field), "right": b.get("metrics", {}).get(field)}
        for field in ("p95_s", "mean_s", "tokens_per_second", "kv_bytes_after")
    ]
    return {
        "status": "INCONCLUSIVE",
        "conditions_match": not differences,
        "different_conditions": differences,
        "measurements": table,
        "reason": "Use calibrated baseline gates with sufficient same-environment samples and measured quality/memory; table alone is not a regression verdict",
    }


class ReportInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    experiment_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    format: Literal["markdown", "json", "csv", "pdf", "docx"] = "markdown"


@router.post("/reports/generate", status_code=202)
def report(payload: ReportInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    owned(s, ExperimentManifest, payload.experiment_id, user)
    job = Job(owner=user["sub"], kind="technical_report", config=payload.model_dump())
    s.add(job)
    s.flush()
    return dispatch_committed(s, job)


@router.get("/reports")
def reports(user=Depends(identity), s=Depends(db)):
    return [
        {
            "id": r.id,
            "experiment_id": r.experiment_id,
            "format": r.format,
            "manifest": r.manifest,
            "download_url": "/api/v1/reports/" + r.id,
        }
        for r in s.scalars(select(TechnicalReport).where(TechnicalReport.owner == user["sub"]))
    ]


@router.get("/reports/{identifier}")
def download(identifier: str, user=Depends(identity), s=Depends(db)):
    row = owned(s, TechnicalReport, identifier, user)
    path = Path(row.artifact_path).resolve()
    if not path.is_relative_to(Path("artifacts/v4/experiments").resolve()) or not path.is_file():
        raise HTTPException(404, "Report artifact unavailable")
    return FileResponse(path, filename=path.name)


@router.get("/reports/{identifier}/bundle")
def download_bundle(identifier: str, user=Depends(identity), s=Depends(db)):
    import io
    import zipfile
    row = owned(s, TechnicalReport, identifier, user)
    path = Path(row.artifact_path).resolve()
    if not path.is_relative_to(Path("artifacts/v4/experiments").resolve()) or not path.is_file():
        raise HTTPException(404, "Report artifact unavailable")
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.write(path, path.name)
        for name in ("observed-metrics.svg", "observed-metrics.pdf", "observed-metrics.png"):
            companion = path.parent / name
            if companion.is_file():
                archive.write(companion, companion.name)
    return Response(output.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": 'attachment; filename="technical-report-bundle.zip"'})
