import asyncio
import hashlib
import json
import time
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, UploadFile, Request
from fastapi.responses import StreamingResponse, Response
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from backend.app.core.config import settings
from backend.app.repositories.db import db, init_db
from backend.app.models.entities import Model, ModelVersion, Job, Dataset, Document, Chunk, Audit
from backend.app.schemas.contracts import (
    Generation,
    ModelCreate,
    Query,
    TrainConfig,
    Completion,
    Batch,
    ToolRequest,
)
from backend.app.security.auth import identity, admin
from backend.app.services.gpu import gpu_status
from backend.app.services.data import validate_dataset, PII
from backend.app.services.search import search
from llm.serving.engine import engine
from rag.retrieval import extract
from backend.app.api.live import router as live_router
from backend.app.api.advanced import router as advanced_router
from backend.app.api.v3 import router as v3_router
from backend.app.api.quality_v3 import router as quality_router
from backend.app.api.regression_v3 import router as regression_router
from backend.app.api.multimodal_v3 import router as multimodal_router
from backend.app.api.adapters_v3 import router as adapters_router
from backend.app.api.engine_v4 import router as engine_router
from backend.app.api.research_v4 import router as research_router
from backend.app.api.cache_v4 import router as cache_router
from backend.app.api.rag_v4 import router as rag_v4_router
from backend.app.api.source_v4 import router as source_router
from backend.app.api.experiments_v4 import router as experiments_router
from backend.app.api.performance_v4 import router as performance_router
from backend.app.services.tracing import TraceMiddleware, stage


@asynccontextmanager
async def lifespan(app):
    init_db()
    yield
    from backend.app.services.inference_v4 import custom_engine, cleanup_tasks
    await custom_engine.unload_model()
    if cleanup_tasks:
        await asyncio.gather(*list(cleanup_tasks), return_exceptions=True)
    await asyncio.to_thread(engine.unload)


app = FastAPI(title="MedLLM-Forge", version="4.0.0", lifespan=lifespan)
app.include_router(live_router)
app.include_router(advanced_router)
app.include_router(v3_router)
app.include_router(quality_router)
app.include_router(regression_router)
app.include_router(multimodal_router)
app.include_router(adapters_router)
app.include_router(engine_router)
app.include_router(research_router)
app.include_router(cache_router)
app.include_router(rag_v4_router)
app.include_router(source_router)
app.include_router(experiments_router)
app.include_router(performance_router)
app.add_middleware(TraceMiddleware)
prefix = "/api/v1"
active = 0
total = 0
failures = 0


def serialize(row):
    return {c.name: getattr(row, c.name) for c in row.__table__.columns}


def audit(s, user, action, detail=None):
    s.add(Audit(owner=user["sub"], action=action, detail=detail or {}))
    s.commit()


def get_model(s, id):
    model = s.get(Model, id)
    if not model:
        raise HTTPException(404, "Model not found")
    return model


@app.get(prefix + "/health")
def health():
    return {
        "status": "ok",
        "version": app.version,
        "synthetic_data_notice": "합성 데이터 전용 · 전문가 검토 필요",
    }


@app.get(prefix + "/ready")
def ready(s=Depends(db)):
    s.execute(text("SELECT 1"))
    return {
        "database": "ready",
        "inference": "ready" if engine.loaded_id else "not_loaded",
        "model": engine.loaded_id,
    }


@app.get(prefix + "/models")
def models(user=Depends(identity), s=Depends(db)):
    return [serialize(r) for r in s.scalars(select(Model))]


@app.post(prefix + "/models", status_code=201)
def register(payload: ModelCreate, user=Depends(identity), s=Depends(db)):
    admin(user)
    row = Model(**payload.model_dump())
    s.add(row)
    try:
        s.commit()
    except IntegrityError:
        s.rollback()
        raise HTTPException(409, "Model name already exists") from None
    version = ModelVersion(
        model_id=row.id,
        revision=row.revision,
        manifest={"license": row.license, "integrity": "safetensors enforced; artifact manifest pending"},
    )
    s.add(version)
    s.commit()
    audit(s, user, "model.register", {"model_id": row.id})
    return serialize(row)


@app.post(prefix + "/models/{id}/load")
async def load(id: str, user=Depends(identity), s=Depends(db)):
    admin(user)
    row = get_model(s, id)
    try:
        await asyncio.to_thread(engine.load, row.repository, row.revision)
    except Exception as exc:
        raise HTTPException(503, "Model load failed: " + type(exc).__name__) from None
    row.status = "loaded"
    s.commit()
    audit(s, user, "model.load", {"model_id": id})
    return serialize(row)


@app.post(prefix + "/models/{id}/unload")
async def unload(id: str, user=Depends(identity), s=Depends(db)):
    admin(user)
    row = get_model(s, id)
    if engine.loaded_id == row.repository:
        await asyncio.to_thread(engine.unload)
    row.status = "registered"
    s.commit()
    return serialize(row)


@app.post(prefix + "/models/{id}/deploy")
@app.post(prefix + "/models/{id}/rollback")
def deployment(id: str, user=Depends(identity), s=Depends(db)):
    admin(user)
    get_model(s, id)
    raise HTTPException(501, "Isolated serving deployment/rollback controller is not implemented")


@app.get(prefix + "/gpus")
@app.get(prefix + "/gpus/metrics")
def gpus(user=Depends(identity)):
    return gpu_status()


@app.post(prefix + "/chat/completions")
async def chat(payload: Generation, request: Request, user=Depends(identity)):
    global active, total, failures
    if not engine.loaded_id:
        raise HTTPException(503, "Load a real model first; mock inference is disabled")
    if payload.model != engine.loaded_id:
        raise HTTPException(404, "Requested model is not loaded")
    if payload.prompt_id:
        from backend.app.repositories.db import Session
        from backend.app.models.v3 import PromptTemplate, PromptVersion
        from backend.app.schemas.contracts import Message
        from llm.quality.prompts import render

        with Session() as session:
            template = session.get(PromptTemplate, payload.prompt_id)
            if not template or template.owner != user["sub"]:
                raise HTTPException(404, "Prompt not found")
            version = session.scalar(
                select(PromptVersion).where(
                    PromptVersion.template_id == template.id, PromptVersion.version == payload.prompt_version
                )
            )
            if not version:
                raise HTTPException(404, "Prompt version not found")
            try:
                rendered = render(version.content, payload.prompt_variables, version.variables)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from None
            payload = payload.model_copy(
                update={
                    "messages": [Message(role="system", content=rendered)]
                    + [message for message in payload.messages if message.role != "system"]
                }
            )
            audit(
                session,
                user,
                "prompt.inference",
                {"prompt_id": template.id, "prompt_version": version.version},
            )
    if active >= settings.max_concurrent:
        raise HTTPException(429, "Inference capacity reached; retry later")
    active += 1
    total += 1

    async def events():
        global active, failures
        try:
            with stage("llm.inference_and_response_streaming"):
                async for item in engine.stream(payload):
                    if await request.is_disconnected():
                        break
                    yield "data: " + item + "\n\n"
        except Exception as exc:
            failures += 1
            yield (
                "data: "
                + json.dumps({"error": {"type": type(exc).__name__, "message": "Inference failed"}})
                + "\n\n"
            )
        finally:
            active -= 1

    if payload.stream:
        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
                **(
                    {"X-Prompt-ID": payload.prompt_id, "X-Prompt-Version": str(payload.prompt_version)}
                    if payload.prompt_id
                    else {}
                ),
            },
        )
    content = ""
    error = None
    start = time.perf_counter()
    async for line in events():
        value = line[6:].strip()
        if value == "[DONE]":
            continue
        item = json.loads(value)
        if "error" in item:
            error = item["error"]
            continue
        content += item["choices"][0].get("delta", {}).get("content", "")
    if error:
        raise HTTPException(502, error)
    return {
        "object": "chat.completion",
        "model": payload.model,
        "choices": [
            {"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}
        ],
        "latency_s": time.perf_counter() - start,
        "usage": None,
        "prompt_provenance": {"id": payload.prompt_id, "version": payload.prompt_version}
        if payload.prompt_id
        else None,
    }


@app.post(prefix + "/completions")
async def completions(payload: Completion, request: Request, user=Depends(identity)):
    values = payload.model_dump(exclude={"prompt"})
    generation = Generation(**values, messages=[{"role": "user", "content": payload.prompt}])
    result = await chat(generation, request, user)
    if not payload.stream:
        return {
            **result,
            "object": "text_completion",
            "choices": [
                {"index": 0, "text": result["choices"][0]["message"]["content"], "finish_reason": "stop"}
            ],
        }

    async def transform():
        async for frame in result.body_iterator:
            if isinstance(frame, bytes):
                frame = frame.decode()
            raw = frame[6:].strip()
            if raw == "[DONE]":
                yield frame
                continue
            item = json.loads(raw)
            if "error" not in item:
                choice = item["choices"][0]
                item["object"] = "text_completion"
                item["choices"] = [
                    {
                        "index": 0,
                        "text": choice.get("delta", {}).get("content", ""),
                        "finish_reason": choice.get("finish_reason"),
                    }
                ]
            yield "data: " + json.dumps(item) + "\n\n"

    return StreamingResponse(transform(), media_type="text/event-stream")


@app.post(prefix + "/batch/completions")
async def batch_completions(payload: Batch, request: Request, user=Depends(identity)):
    if any(item.stream for item in payload.requests):
        raise HTTPException(422, "Batch requires stream=false")
    results = []
    for index, item in enumerate(payload.requests):
        try:
            results.append({"index": index, "response": await chat(item, request, user)})
        except HTTPException as exc:
            results.append({"index": index, "error": {"status": exc.status_code, "detail": exc.detail}})
    return {"results": results, "mode": "bounded_sequential"}


@app.post(prefix + "/tools/call")
def tool_call(payload: ToolRequest, user=Depends(identity), s=Depends(db)):
    from agents.tools import call_tool

    try:
        result = call_tool(payload.name, payload.arguments, context={"session": s, "owner": user["sub"]})
    except (ValueError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from None
    audit(s, user, "tool.execute", {"name": payload.name})
    return result


async def read_upload(file):
    raw = await file.read(settings.max_upload_bytes + 1)
    if len(raw) > settings.max_upload_bytes:
        raise HTTPException(413, "Upload too large")
    return raw


@app.post(prefix + "/datasets", status_code=201)
async def upload_dataset(file: UploadFile, user=Depends(identity), s=Depends(db)):
    admin(user)
    raw = await read_upload(file)
    try:
        rows, report = validate_dataset(raw)
    except (ValueError, UnicodeError) as exc:
        raise HTTPException(422, str(exc)) from None
    digest = hashlib.sha256(raw).hexdigest()
    path = Path("artifacts/datasets") / (digest + ".jsonl")
    path.parent.mkdir(exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    row = Dataset(
        owner=user["sub"],
        name=Path(file.filename or "dataset.jsonl").name,
        count=len(rows),
        path=str(path),
        report=report,
    )
    s.add(row)
    s.commit()
    return serialize(row)


@app.get(prefix + "/datasets")
def datasets(user=Depends(identity), s=Depends(db)):
    return [serialize(r) for r in s.scalars(select(Dataset).where(Dataset.owner == user["sub"]))]


def enqueue(s, user, kind, config):
    from backend.app.services.job_queue import submit_job

    return submit_job(s, user, kind, config)


@app.post(prefix + "/training/jobs", status_code=202)
def start_training(payload: TrainConfig, user=Depends(identity), s=Depends(db)):
    admin(user)
    ds = s.get(Dataset, payload.dataset_id)
    if not ds or ds.owner != user["sub"]:
        raise HTTPException(404, "Dataset not found")
    return enqueue(s, user, "training", payload.model_dump())


@app.get(prefix + "/training/jobs")
def training_jobs(user=Depends(identity), s=Depends(db)):
    return [
        serialize(j) for j in s.scalars(select(Job).where(Job.owner == user["sub"], Job.kind == "training"))
    ]


@app.get(prefix + "/training/jobs/{id}")
def job_detail(id: str, user=Depends(identity), s=Depends(db)):
    job = s.get(Job, id)
    if not job or job.owner != user["sub"]:
        raise HTTPException(404, "Job not found")
    return serialize(job)


@app.post(prefix + "/training/jobs/{id}/stop")
def stop(id: str, user=Depends(identity), s=Depends(db)):
    admin(user)
    job_detail(id, user, s)
    job = s.get(Job, id)
    if job.status not in ("QUEUED", "RUNNING"):
        raise HTTPException(409, "Job is not active")
    target = Path("artifacts/training") / id
    target.mkdir(parents=True, exist_ok=True)
    (target / "STOP").touch()
    job.status = "CANCELLED"
    s.commit()
    return serialize(job)


@app.post(prefix + "/training/jobs/{id}/resume")
def resume(id: str, user=Depends(identity), s=Depends(db)):
    admin(user)
    job_detail(id, user, s)
    job = s.get(Job, id)
    if job.status not in ("CANCELLED", "FAILED"):
        raise HTTPException(409, "Job cannot resume")
    checkpoints = sorted(
        (Path("artifacts/training") / id).glob("checkpoint-*"), key=lambda p: int(p.name.split("-")[-1])
    )
    if not checkpoints:
        raise HTTPException(409, "No checkpoint available")
    (Path("artifacts/training") / id / "STOP").unlink(missing_ok=True)
    job.config = {**job.config, "resume_from_checkpoint": str(checkpoints[-1])}
    job.status = "QUEUED"
    s.commit()
    from backend.app.workers.tasks import execute

    execute.apply_async(args=[id], task_id=id, retry=False)
    return serialize(job)


@app.post(prefix + "/benchmark/run", status_code=202)
def run_benchmark(config: dict, user=Depends(identity), s=Depends(db)):
    admin(user)
    return enqueue(s, user, "benchmark", config)


@app.post(prefix + "/evaluation/run", status_code=202)
def run_evaluation(config: dict, user=Depends(identity), s=Depends(db)):
    admin(user)
    return enqueue(s, user, "evaluation", config)


@app.get(prefix + "/benchmark/results")
def benchmark_results(user=Depends(identity), s=Depends(db)):
    return [
        serialize(j) for j in s.scalars(select(Job).where(Job.owner == user["sub"], Job.kind == "benchmark"))
    ]


@app.get(prefix + "/evaluation/results")
def evaluation_results(user=Depends(identity), s=Depends(db)):
    return [
        serialize(j) for j in s.scalars(select(Job).where(Job.owner == user["sub"], Job.kind == "evaluation"))
    ]


@app.post(prefix + "/documents/upload", status_code=201)
async def upload_document(file: UploadFile, user=Depends(identity), s=Depends(db)):
    raw = await read_upload(file)
    try:
        pages = extract(raw, Path(file.filename or "").suffix.lower())
    except ImportError:
        raise HTTPException(503, "Install optional RAG parser dependencies for PDF/DOCX") from None
    except (ValueError, UnicodeError):
        raise HTTPException(422, "Invalid document") from None
    if PII.search(" ".join(t for _, t in pages)):
        raise HTTPException(422, "Possible personal information; redact before upload")
    row = Document(
        owner=user["sub"], name=Path(file.filename or "document").name, digest=hashlib.sha256(raw).hexdigest()
    )
    s.add(row)
    s.flush()
    for page, content in pages:
        for start in range(0, len(content), 600):
            s.add(Chunk(document_id=row.id, page=page, text=content[start : start + 800]))
    s.commit()
    audit(s, user, "document.upload", {"document_id": row.id})
    return serialize(row)


@app.post(prefix + "/rag/search")
def rag_search(payload: Query, user=Depends(identity), s=Depends(db)):
    return {
        "results": search(s, user["sub"], payload.query, payload.top_k),
        "mode": "BM25",
        "dense_status": "optional_not_connected",
    }


@app.post(prefix + "/rag/query")
def rag_query(payload: Query, user=Depends(identity), s=Depends(db)):
    hits = search(s, user["sub"], payload.query, payload.top_k)
    return {
        "status": "pending_review" if hits else "insufficient_evidence",
        "answer": None,
        "evidence": hits,
        "reason": "Extractive evidence only; grounded model generation pending",
        "review_required": True,
    }


@app.post(prefix + "/agents/run")
def agents_run(payload: Query, user=Depends(identity), s=Depends(db)):
    try:
        from agents.workflow import run_workflow

        result = run_workflow(payload.query, search(s, user["sub"], payload.query, payload.top_k))
    except ImportError:
        raise HTTPException(503, "Install rag/requirements.txt for LangGraph") from None
    job = Job(owner=user["sub"], kind="agent", status="COMPLETED", progress=100, result=result)
    s.add(job)
    s.commit()
    return serialize(job)


@app.get(prefix + "/agents/executions")
def executions(user=Depends(identity), s=Depends(db)):
    return [serialize(j) for j in s.scalars(select(Job).where(Job.owner == user["sub"], Job.kind == "agent"))]


@app.get(prefix + "/metrics")
def metrics(user=Depends(identity)):
    return {
        "requests": total,
        "active": active,
        "errors": failures,
        "gpu": gpu_status(),
        "model": engine.loaded_id,
    }


@app.get("/metrics", include_in_schema=False)
def prometheus():
    return Response(
        f"forge_requests_total {total}\nforge_errors_total {failures}\nforge_active_requests {active}\n",
        media_type="text/plain",
    )


@app.get(prefix + "/audit-logs")
def audits(user=Depends(identity), s=Depends(db)):
    admin(user)
    return [serialize(r) for r in s.scalars(select(Audit).order_by(Audit.created_at.desc()).limit(100))]
