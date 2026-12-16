from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from backend.app.security.auth import identity
from backend.app.repositories.db import db
from backend.app.models.v4 import CacheStatistic
from backend.app.services import cache_v4 as service

router = APIRouter(prefix="/api/v1/cache", tags=["V4 cache"])


@router.get("/statistics")
def statistics(user=Depends(identity)):
    return {
        "namespaces": [
            {"namespace_hash": name, **service.memory.statistics(context)}
            for name, context in service.owned_contexts(user).items()
        ],
        "redis": service.redis_status,
        "semantic_enabled": False,
        "policy": "explicit low-risk opt-in only; PII/state-changing tools bypass",
    }


class InvalidateInput(BaseModel):
    namespace_hash: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")


@router.post("/invalidate")
def invalidate(payload: InvalidateInput, user=Depends(identity), s=Depends(db)):
    contexts = service.owned_contexts(user)
    if payload.namespace_hash:
        if payload.namespace_hash not in contexts:
            raise HTTPException(404, "Cache namespace not found")
        contexts = {payload.namespace_hash: contexts[payload.namespace_hash]}
    removed = 0
    for name, context in contexts.items():
        removed += service.invalidate(context)
        s.add(
            CacheStatistic(
                owner=user["sub"],
                namespace_hash=name,
                data=service.memory.statistics(context),
                mode="measured_cache_counter",
            )
        )
    s.commit()
    return {"invalidated_entries": removed, "scope": "authenticated owner namespaces only"}
