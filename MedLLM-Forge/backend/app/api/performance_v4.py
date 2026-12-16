import json
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select
from backend.app.repositories.db import db
from backend.app.security.auth import identity, admin
from backend.app.models.v4 import PerformanceBaseline, RegressionCheck
from backend.app.services.data import PII
from llm.benchmark.regression import check_regression, CONDITIONS

router = APIRouter(prefix="/api/v1/performance", tags=["V4 regression gates"])


class PerformanceReport(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    model_revision: str = Field(min_length=1, max_length=512)
    tokenizer_revision: str = Field(min_length=1, max_length=256)
    hardware_fingerprint: str = Field(min_length=1, max_length=256)
    dataset_hash: str = Field(min_length=1, max_length=256)
    input_length: int = Field(ge=1, le=100000)
    generation_config: dict
    repeats: int = Field(ge=1, le=10000)
    backend: str = Field(min_length=1, max_length=64)
    precision: str = Field(min_length=1, max_length=32)
    latency_samples_s: list[Annotated[float, Field(gt=0, allow_inf_nan=False)]] = Field(
        min_length=1, max_length=10000
    )
    throughput: float | None = Field(default=None, ge=0)
    memory_bytes: int | None = Field(default=None, ge=0)
    quality: float | None = Field(default=None, ge=0, le=1)
    error_rate: float | None = Field(default=None, ge=0, le=1)


def validate_report(payload):
    value = payload.model_dump()
    if PII.search(json.dumps(value, ensure_ascii=False)):
        raise HTTPException(422, "Remove possible personal information")
    allowed = {
        "max_new_tokens",
        "max_tokens",
        "temperature",
        "top_k",
        "top_p",
        "seed",
        "stop",
        "candidate_count",
        "timeout_seconds",
    }
    if set(value["generation_config"]) - allowed:
        raise HTTPException(422, "Unknown generation config field; credentials must not be stored")
    return value


class BaselineInput(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    report: PerformanceReport


@router.post("/baselines", status_code=201)
def baseline(payload: BaselineInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    value = validate_report(payload.report)
    row = PerformanceBaseline(
        owner=user["sub"],
        name=payload.name,
        conditions={field: value[field] for field in CONDITIONS},
        metrics=value,
        mode="operator_supplied_measured_report",
    )
    s.add(row)
    s.commit()
    return {
        "id": row.id,
        "name": row.name,
        "self_check": check_regression(value, value),
        "provenance": "operator supplied; measurements not independently attested",
    }


@router.get("/baselines")
def baselines(user=Depends(identity), s=Depends(db)):
    return [
        {"id": r.id, "name": r.name, "conditions": r.conditions, "metrics": r.metrics}
        for r in s.scalars(select(PerformanceBaseline).where(PerformanceBaseline.owner == user["sub"]))
    ]


class CheckInput(BaseModel):
    baseline_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    candidate: PerformanceReport


@router.post("/check")
def check(payload: CheckInput, user=Depends(identity), s=Depends(db)):
    row = s.get(PerformanceBaseline, payload.baseline_id)
    if not row or row.owner != user["sub"]:
        raise HTTPException(404, "Baseline not found")
    result = check_regression(row.metrics, validate_report(payload.candidate))
    s.add(RegressionCheck(owner=user["sub"], baseline_id=row.id, data=result, mode="same_condition_gate"))
    s.commit()
    return result
