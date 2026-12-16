import asyncio
from dataclasses import asdict
import json
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from backend.app.security.auth import identity, admin
from backend.app.repositories.db import db
from backend.app.models.entities import Job
from backend.app.models.v4 import InferenceEngine, EngineRequestRecord, TokenEvent
from backend.app.services import inference_v4 as service
from backend.app.services.data import PII
from llm.inference_engine import GenerationOptions
from llm.inference_engine.exceptions import ModelUnavailableError, QueueCapacityError, RequestNotFoundError

router = APIRouter(prefix="/api/v1/engine", tags=["V4 engine"])


class LoadInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    training_job_id: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")
    seed: int = Field(default=7, ge=0, le=2147483647)


class GenerateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prompt: str = Field(min_length=1, max_length=16000)
    max_new_tokens: int = Field(default=16, ge=1, le=128)
    temperature: float = Field(default=0, ge=0, le=2)
    top_k: int = Field(default=20, ge=0, le=259)
    top_p: float = Field(default=0.9, gt=0, le=1)
    seed: int = Field(default=7, ge=0, le=2147483647)
    stop: list[str] = Field(default_factory=list, max_length=8)
    timeout_seconds: float = Field(default=30, gt=0, le=300)
    save_tokens: bool = False
    use_exact_cache: bool = False
    low_risk_synthetic: bool = False


@router.post("/load")
async def load(payload: LoadInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    checkpoint = None
    if payload.training_job_id:
        job = s.get(Job, payload.training_job_id)
        if not job or job.owner != user["sub"] or job.kind != "transformer_train" or job.status != "VERIFIED":
            raise HTTPException(404, "Owned verified training job required")
        checkpoint = Path("artifacts/custom_model") / job.id / "checkpoint.pt"
    try:
        health = await service.custom_engine.load_model(checkpoint, payload.seed)
    except ImportError:
        raise HTTPException(
            503, "Install the optional PyTorch CPU/GPU runtime before loading the custom engine"
        ) from None
    except (ValueError, OSError) as exc:
        raise HTTPException(409, type(exc).__name__ + ": " + str(exc)[:150]) from None
    row = InferenceEngine(
        owner=user["sub"],
        backend="custom",
        model_revision=health["model_revision"],
        mode="educational",
        config={"seed": payload.seed, "training_job_id": payload.training_job_id},
    )
    s.add(row)
    try:
        s.commit()
    except Exception:
        await service.custom_engine.unload_model()
        raise
    service.engine_record_id = row.id
    return {"id": row.id, **health}


@router.post("/unload")
async def unload(user=Depends(identity), s=Depends(db)):
    admin(user)
    await service.custom_engine.unload_model()
    if service.engine_record_id:
        row = s.get(InferenceEngine, service.engine_record_id)
        if row:
            row.status = "UNLOADED"
            s.commit()
    service.engine_record_id = None
    return service.custom_engine.health_check()


def submit(payload, user, session):
    options = GenerationOptions(
        **payload.model_dump(
            exclude={"prompt", "save_tokens", "stop", "use_exact_cache", "low_risk_synthetic"}
        ),
        stop=tuple(payload.stop),
    )
    try:
        request = service.custom_engine.submit(user["sub"], payload.prompt, options)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except ModelUnavailableError as exc:
        raise HTTPException(503, str(exc)) from None
    except QueueCapacityError as exc:
        raise HTTPException(429, str(exc)) from None
    record = EngineRequestRecord(
        id=request.identifier,
        owner=user["sub"],
        engine_id=service.engine_record_id,
        state="QUEUED",
        config=asdict(options),
        mode="measured_custom",
        sensitive=int(bool(PII.search(payload.prompt))),
    )
    session.add(record)
    try:
        session.commit()
    except Exception:
        request.cancel_requested = True
        raise
    return request


def persist(identifier, owner, final, tokens, save_tokens):
    from backend.app.repositories.db import Session

    with Session() as session:
        row = session.get(EngineRequestRecord, identifier)
        if not row or row.owner != owner:
            return
        if row.summary:
            return
        sensitive = row.sensitive or bool(PII.search(final.get("text", "")))
        row.state, row.sensitive = final["state"], int(sensitive)
        row.summary = {k: v for k, v in final.items() if k not in {"text", "tokens"}}
        if save_tokens and not sensitive:
            session.add_all(TokenEvent(request_id=identifier, sequence=t["sequence"], data=t) for t in tokens)
        session.commit()


@router.post("/generate")
async def generate(payload: GenerateInput, user=Depends(identity), s=Depends(db)):
    from backend.app.services import cache_v4
    from llm.caching import CachePolicy
    import time
    import uuid

    started = time.perf_counter()
    context = None
    if (
        payload.use_exact_cache
        and payload.low_risk_synthetic
        and CachePolicy(high_risk=False).allowed(payload.prompt)
    ):
        if not service.custom_engine.runner:
            raise HTTPException(503, "Load a model before using versioned cache")
        context = cache_v4.context_for(
            user,
            service.custom_engine.model_revision,
            payload.model_dump(exclude={"prompt", "save_tokens", "use_exact_cache", "low_risk_synthetic"}),
        )
        cached = await asyncio.to_thread(cache_v4.get, context, payload.prompt)
        if cached:
            cache_identifier = uuid.uuid4().hex
            cache_summary = {
                "cache_hit": True,
                "inference_performed": False,
                "output_tokens": cached["output_tokens"],
                "elapsed_s": time.perf_counter() - started,
            }
            s.add(
                EngineRequestRecord(
                    id=cache_identifier,
                    owner=user["sub"],
                    engine_id=service.engine_record_id,
                    state="COMPLETED",
                    config=context.generation_config,
                    summary=cache_summary,
                    sensitive=0,
                    mode="exact_cache_hit",
                )
            )
            s.commit()
            return {
                "id": cache_identifier,
                "state": "COMPLETED",
                "text": cached["answer"],
                "output_tokens": cached["output_tokens"],
                "elapsed_s": time.perf_counter() - started,
                "cache_hit": True,
                "inference_performed": False,
                "tokens": [],
                "sensitive": False,
            }
    request = submit(payload, user, s)
    events = [event async for event in service.custom_engine.events(request)]
    tokens, final = [e for e in events if e["type"] == "token"], events[-1]
    await asyncio.to_thread(persist, request.identifier, user["sub"], final, tokens, payload.save_tokens)
    if context and final["state"] == "COMPLETED":
        stored = await asyncio.to_thread(
            cache_v4.put, context, payload.prompt, final["text"], final["output_tokens"], final["elapsed_s"]
        )
        if stored:
            from backend.app.models.v4 import CacheEntry

            s.add(
                CacheEntry(
                    owner=user["sub"],
                    namespace_hash=context.namespace(),
                    key_hash=context.key(payload.prompt).split(":", 1)[1],
                    metadata_json={
                        "role": "cache_write_audit_pointer",
                        "ttl_s": 300,
                        "expires_at_epoch": time.time() + 300,
                        "answer_stored_in_sql": False,
                    },
                    mode="exact_cache_metadata",
                )
            )
            s.commit()
    return {
        **final,
        "tokens": tokens,
        "sensitive": bool(PII.search(payload.prompt) or PII.search(final.get("text", ""))),
    }


@router.post("/stream")
async def stream(payload: GenerateInput, http_request: Request, user=Depends(identity), s=Depends(db)):
    request = submit(payload, user, s)

    async def events():
        tokens, final = [], None
        try:
            async for event in service.custom_engine.events(request):
                if event["type"] == "token":
                    tokens.append(event)
                else:
                    event = {
                        **event,
                        "sensitive": bool(PII.search(payload.prompt) or PII.search(event.get("text", ""))),
                    }
                    final = event
                if await http_request.is_disconnected():
                    break
                yield "data: " + json.dumps(event, ensure_ascii=False) + "\n\n"
        finally:

            async def cleanup(terminal):
                if terminal is None:
                    await service.custom_engine.cancel_request(request.identifier, user["sub"])
                    async for event in service.custom_engine.events(request):
                        if event["type"] == "done":
                            terminal = event
                if terminal:
                    await asyncio.to_thread(
                        persist, request.identifier, user["sub"], terminal, tokens, payload.save_tokens
                    )

            task = asyncio.create_task(cleanup(final))
            service.cleanup_tasks.add(task)
            task.add_done_callback(service.cleanup_tasks.discard)
            await asyncio.shield(task)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"X-Request-ID": request.identifier, "Cache-Control": "no-cache"},
    )


class CancelInput(BaseModel):
    request_id: str = Field(pattern=r"^[a-f0-9]{32}$")


@router.post("/cancel")
async def cancel(payload: CancelInput, user=Depends(identity)):
    try:
        return await service.custom_engine.cancel_request(payload.request_id, user["sub"])
    except RequestNotFoundError:
        raise HTTPException(404, "Request not found") from None


@router.get("/requests")
def requests(user=Depends(identity), s=Depends(db)):
    return [
        {"id": row.id, "state": row.state, "summary": row.summary, "sensitive": bool(row.sensitive)}
        for row in s.scalars(
            select(EngineRequestRecord)
            .where(EngineRequestRecord.owner == user["sub"])
            .order_by(EngineRequestRecord.created_at.desc())
            .limit(100)
        )
    ]


@router.get("/metrics")
def metrics(user=Depends(identity)):
    admin(user)
    return {"health": service.custom_engine.health_check(), **service.custom_engine.get_metrics()}


class TokenizeInput(BaseModel):
    text: str = Field(min_length=1, max_length=16000)


@router.post("/tokenize")
def tokenize(payload: TokenizeInput, user=Depends(identity)):
    ids = service.custom_engine.tokenizer.encode(payload.text)
    return {
        "input_tokens": len(ids),
        "tokenizer": "educational UTF-8 byte tokenizer",
        "tokens": [
            {
                "token_id": value,
                "position_id": i,
                "token_label": service.custom_engine.tokenizer.token_label(value),
            }
            for i, value in enumerate(ids)
        ],
    }
