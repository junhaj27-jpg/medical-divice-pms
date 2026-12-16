import json
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from backend.app.repositories.db import db
from backend.app.security.auth import identity, admin
from backend.app.models.v3 import (
    PromptTemplate,
    PromptVersion,
    DriftBaseline,
    DriftObservation,
    UserFeedback,
    FeedbackReview,
)
from llm.quality.prompts import variables, render
from llm.quality.drift import analyze
from backend.app.services.data import PII

router = APIRouter(prefix="/api/v3", tags=["V3 quality"])


def serialize(row):
    return {c.name: getattr(row, c.name) for c in row.__table__.columns}


def owned(s, cls, identifier, user):
    row = s.get(cls, identifier)
    if not row or row.owner != user["sub"]:
        raise HTTPException(404, "Record not found")
    return row


class PromptInput(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    kind: str = Field(default="review", max_length=64)
    content: str = Field(min_length=1, max_length=16000)
    variables: dict[str, str] = Field(default_factory=dict)


@router.post("/prompts", status_code=201)
def create_prompt(payload: PromptInput, user=Depends(identity), s=Depends(db)):
    try:
        if set(variables(payload.content)) != set(payload.variables):
            raise ValueError("Declared variables must match template")
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    template = PromptTemplate(owner=user["sub"], name=payload.name, kind=payload.kind)
    s.add(template)
    s.flush()
    version = PromptVersion(
        template_id=template.id, version=1, content=payload.content, variables=payload.variables
    )
    s.add(version)
    s.commit()
    return {"template": serialize(template), "version": serialize(version)}


@router.get("/prompts")
def prompts(user=Depends(identity), s=Depends(db)):
    return [
        serialize(r) for r in s.scalars(select(PromptTemplate).where(PromptTemplate.owner == user["sub"]))
    ]


@router.get("/prompts/{identifier}/versions")
def versions(identifier: str, user=Depends(identity), s=Depends(db)):
    owned(s, PromptTemplate, identifier, user)
    return [
        serialize(r)
        for r in s.scalars(
            select(PromptVersion)
            .where(PromptVersion.template_id == identifier)
            .order_by(PromptVersion.version)
        )
    ]


@router.post("/prompts/{identifier}/versions", status_code=201)
def add_version(identifier: str, payload: PromptInput, user=Depends(identity), s=Depends(db)):
    owned(s, PromptTemplate, identifier, user)
    try:
        if set(variables(payload.content)) != set(payload.variables):
            raise ValueError("Declared variables must match")
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    latest = s.scalar(
        select(PromptVersion)
        .where(PromptVersion.template_id == identifier)
        .order_by(PromptVersion.version.desc())
        .limit(1)
    )
    row = PromptVersion(
        template_id=identifier,
        version=latest.version + 1,
        content=payload.content,
        variables=payload.variables,
    )
    s.add(row)
    try:
        s.commit()
    except Exception:
        s.rollback()
        raise HTTPException(409, "Concurrent version update; retry") from None
    return serialize(row)


@router.post("/prompts/{identifier}/render")
def render_prompt(identifier: str, values: dict, version: int = 1, user=Depends(identity), s=Depends(db)):
    owned(s, PromptTemplate, identifier, user)
    row = s.scalar(
        select(PromptVersion).where(PromptVersion.template_id == identifier, PromptVersion.version == version)
    )
    if not row:
        raise HTTPException(404, "Version not found")
    try:
        return {
            "text": render(row.content, values, row.variables),
            "prompt_id": identifier,
            "version": version,
        }
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


class BaselineInput(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    values: list[float] = Field(min_length=1, max_length=10000)


@router.post("/drift/baselines", status_code=201)
def baseline(payload: BaselineInput, user=Depends(identity), s=Depends(db)):
    try:
        analyze(payload.values, payload.values)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    row = DriftBaseline(
        owner=user["sub"], name=payload.name, data={"values": payload.values}, mode="user_input"
    )
    s.add(row)
    s.commit()
    return serialize(row)


@router.post("/drift/{identifier}/analyze")
def observe(identifier: str, payload: BaselineInput, user=Depends(identity), s=Depends(db)):
    row = owned(s, DriftBaseline, identifier, user)
    try:
        result = analyze(row.data["values"], payload.values)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    observation = DriftObservation(
        owner=user["sub"], baseline_id=identifier, result=result, mode="user_input"
    )
    s.add(observation)
    s.commit()
    return serialize(observation)


class FeedbackInput(BaseModel):
    rating: int = Field(ge=1, le=5)
    liked: bool | None = None
    corrected_answer: str = Field(default="", max_length=16000)
    source: str = Field(default="", max_length=2000)


@router.post("/feedback", status_code=201)
def feedback(payload: FeedbackInput, user=Depends(identity), s=Depends(db)):
    if PII.search(payload.model_dump_json()):
        raise HTTPException(422, "Remove possible personal information before submission")
    row = UserFeedback(owner=user["sub"], data=payload.model_dump())
    s.add(row)
    s.commit()
    return serialize(row)


class ReviewInput(BaseModel):
    approve: bool
    quality_verified: bool = False
    note: str = Field(default="", max_length=2000)


@router.post("/feedback/{identifier}/review")
def review_feedback(identifier: str, payload: ReviewInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    row = owned(s, UserFeedback, identifier, user)
    if PII.search(json.dumps(row.data, ensure_ascii=False)):
        raise HTTPException(422, "PII review required")
    decision = (
        "APPROVED" if payload.approve and payload.quality_verified and row.data.get("source") else "REJECTED"
    )
    row.status = decision
    s.add(
        FeedbackReview(
            feedback_id=identifier, reviewer=user["sub"], decision=decision, detail=payload.model_dump()
        )
    )
    s.commit()
    return serialize(row)


@router.get("/feedback/export")
def export_feedback(user=Depends(identity), s=Depends(db)):
    from llm.quality.feedback import curate

    rows = s.scalars(
        select(UserFeedback).where(UserFeedback.owner == user["sub"], UserFeedback.status == "APPROVED")
    )
    candidates = []
    for row in rows:
        review = s.scalar(
            select(FeedbackReview)
            .where(FeedbackReview.feedback_id == row.id)
            .order_by(FeedbackReview.created_at.desc())
            .limit(1)
        )
        if review and review.decision == "APPROVED":
            candidates.append(
                {
                    **row.data,
                    "id": row.id,
                    "expert_approved": True,
                    "quality_verified": review.detail["quality_verified"],
                    "reviewer": review.reviewer,
                }
            )
    return curate(candidates)
