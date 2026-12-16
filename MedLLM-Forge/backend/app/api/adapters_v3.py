from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from backend.app.security.auth import identity, admin
from backend.app.repositories.db import db
from backend.app.models.entities import Job, Model
from backend.app.models.v3 import AdapterVersion

router = APIRouter(prefix="/api/v3/adapters", tags=["V3 adapters"])


class AdapterInput(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    version: str = Field(min_length=1, max_length=64)
    base_job_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    rank: int = Field(default=2, ge=1, le=16)
    seed: int = Field(default=7, ge=0, le=2147483647)


@router.post("", status_code=201)
def register(payload: AdapterInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    job = s.get(Job, payload.base_job_id)
    if not job or job.owner != user["sub"] or job.kind != "transformer_train" or job.status != "VERIFIED":
        raise HTTPException(404, "Owned verified Tiny training job required")
    model_id = job.result.get("registry_model_id")
    if not model_id or not s.get(Model, model_id):
        raise HTTPException(409, "Retrain with V3 model registration enabled")
    # Explicit untrained identity adapter for compatibility/isolation experiments.
    row = AdapterVersion(owner=user["sub"], mode="untrained_fixture", name=payload.name, version=payload.version,
                         base_model_id=model_id, manifest={"base_job_id": job.id, "rank": payload.rank,
                             "seed": payload.seed, "base_fingerprint": job.result["base_fingerprint"],
                             "trained": False, "initialization": "random A, zero B; identity delta"})
    s.add(row)
    try:
        s.commit()
    except Exception:
        s.rollback()
        raise HTTPException(409, "Adapter version already exists") from None
    return {"id": row.id, "manifest": row.manifest}


@router.get("")
def list_versions(user=Depends(identity), s=Depends(db)):
    return [{"id": r.id, "name": r.name, "version": r.version, "active": bool(r.active),
             "base_model_id": r.base_model_id, "manifest": r.manifest}
            for r in s.scalars(select(AdapterVersion).where(AdapterVersion.owner == user["sub"]))]


class ActivationInput(BaseModel):
    active: bool


@router.post("/{identifier}/activate")
def activate(identifier: str, payload: ActivationInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    row = s.get(AdapterVersion, identifier)
    if not row or row.owner != user["sub"]:
        raise HTTPException(404, "Adapter not found")
    row.active = int(payload.active)
    s.commit()
    return {"id": row.id, "active": bool(row.active), "trained": row.manifest["trained"]}


def request_registry(model, row):
    import torch
    from llm.serving.multi_lora import AdapterRegistry
    registry = AdapterRegistry(model)
    matrices = {}
    generator = torch.Generator().manual_seed(row.manifest["seed"])
    rank = row.manifest["rank"]
    for name, parameter in model.named_parameters():
        if name.endswith(("attention.q.weight", "attention.v.weight")):
            matrices[name] = (torch.randn(rank, parameter.shape[1], generator=generator) * 0.01,
                              torch.zeros(parameter.shape[0], rank), 1.0)
    registry.register(row.id, row.manifest["base_fingerprint"], matrices, trained=False,
                      provenance="explicit identity fixture; not a trained adapter")
    registry.activate(row.id)
    return registry
