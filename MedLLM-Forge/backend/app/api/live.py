import asyncio
import json
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from backend.app.security.auth import identity
from backend.app.repositories.db import db, Session
from backend.app.models.entities import Job

router = APIRouter(prefix="/api/v1")


def owned_job(s, identifier, user):
    job = s.get(Job, identifier)
    if not job or job.owner != user["sub"]:
        raise HTTPException(404, "Job not found")
    return job


def metrics_for(identifier):
    path = Path("artifacts/training") / identifier / "metrics.jsonl"
    if not path.is_file():
        return []
    # Bounded tail; no user-controlled paths are accepted.
    with path.open("rb") as file:
        file.seek(max(0, path.stat().st_size - 256_000))
        data = file.read().decode("utf-8", errors="replace").splitlines()
    rows = []
    for line in data:
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows[-1000:]


@router.get("/training/jobs/{identifier}/metrics")
def training_metrics(identifier: str, user=Depends(identity), s=Depends(db)):
    owned_job(s, identifier, user)
    return {"metrics": metrics_for(identifier)}


@router.get("/jobs/{identifier}")
def get_job(identifier: str, user=Depends(identity), s=Depends(db)):
    job = owned_job(s, identifier, user)
    return {
        "id": job.id,
        "kind": job.kind,
        "status": job.status,
        "progress": job.progress,
        "result": job.result,
        "error": job.error,
    }


@router.get("/jobs/{identifier}/events")
def job_events(identifier: str, user=Depends(identity), s=Depends(db)):
    owned_job(s, identifier, user)

    async def events():
        for _ in range(180):
            with Session() as fresh:
                job = owned_job(fresh, identifier, user)
                yield (
                    "data: "
                    + json.dumps(
                        {"status": job.status, "progress": job.progress, "metrics": metrics_for(identifier)}
                    )
                    + "\n\n"
                )
                if job.status not in ("QUEUED", "RUNNING"):
                    break
            await asyncio.sleep(1)

    return StreamingResponse(events(), media_type="text/event-stream")


@router.websocket("/ws/jobs/{identifier}")
async def job_socket(socket: WebSocket, identifier: str):
    await socket.accept()
    try:
        handshake = await asyncio.wait_for(socket.receive_json(), timeout=5)
        user = identity("Bearer " + handshake.get("token", ""))
        with Session() as s:
            owned_job(s, identifier, user)
        for _ in range(180):
            with Session() as s:
                job = owned_job(s, identifier, user)
                await socket.send_json(
                    {"status": job.status, "progress": job.progress, "metrics": metrics_for(identifier)}
                )
                if job.status not in ("QUEUED", "RUNNING"):
                    break
            await asyncio.sleep(1)
        await socket.close()
    except (HTTPException, ValueError, TimeoutError):
        await socket.close(code=1008)
    except WebSocketDisconnect:
        pass
