import asyncio
import hashlib
import os
from pathlib import Path
import tempfile
import time
from fastapi import APIRouter, Depends, UploadFile, Form, HTTPException, WebSocket, WebSocketDisconnect
from backend.app.repositories.db import db, Session
from backend.app.security.auth import identity, authenticate
from backend.app.models.v3 import MultimodalDocument, ExtractionResult, TranscriptionSession
from backend.app.services.data import PII

router = APIRouter(prefix="/api/v3", tags=["V3 multimodal"])


@router.post("/multimodal/extract")
async def extract_document(
    file: UploadFile, rights_confirmed: bool = Form(False), user=Depends(identity), s=Depends(db)
):
    from multimodal.document import extract
    from multimodal.extraction import review_document

    if not rights_confirmed:
        raise HTTPException(422, "Confirm source rights")
    raw = await file.read(10 * 1024 * 1024 + 1)
    if len(raw) > 10 * 1024 * 1024:
        raise HTTPException(413, "Maximum file size 10 MB")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".txt", ".md", ".csv", ".pdf", ".png", ".jpg", ".jpeg", ".tiff"}:
        raise HTTPException(422, "Unsupported file type")
    directory = Path("artifacts/multimodal-temp")
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=directory, suffix=suffix, delete=False) as stream:
        path = Path(stream.name)
        stream.write(raw)
    try:
        extraction = await asyncio.to_thread(extract, path, True)
        packet = review_document(extraction)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    finally:
        path.unlink(missing_ok=True)
    row = MultimodalDocument(
        owner=user["sub"],
        mode="local_extraction",
        manifest={
            "sha256": hashlib.sha256(raw).hexdigest(),
            "suffix": suffix,
            "rights_confirmed": True,
            "status": extraction.status,
            "engine": extraction.engine,
            "reason": extraction.reason,
            "raw_file_retained": False,
        },
    )
    s.add(row)
    s.flush()
    s.add(ExtractionResult(owner=user["sub"], document_id=row.id, data=packet, mode="local_extraction"))
    s.commit()
    return {"id": row.id, "manifest": row.manifest, "extraction": packet}


@router.websocket("/ws/audio")
async def audio_socket(socket: WebSocket):
    """Opt-in PCM16 mono/16kHz; memory-only audio, bounded VAD segments."""
    await socket.accept()
    identifier = None
    try:
        hello = await asyncio.wait_for(socket.receive_json(), 5)
        user = authenticate("Bearer " + hello.get("token", ""))
        if hello.get("consent") is not True or hello.get("sample_rate") != 16000:
            await socket.close(code=1008)
            return
        model_directory = os.getenv("FORGE_WHISPER_MODEL_DIR", "")
        if not model_directory or not Path(model_directory).is_dir():
            await socket.send_json(
                {
                    "status": "BLOCKED",
                    "reason": "Configure an approved local Whisper model; no download attempted",
                }
            )
            await socket.close()
            return
        import numpy as np
        from multimodal.audio import voiced, transcribe

        with Session() as s:
            row = TranscriptionSession(
                owner=user["sub"],
                mode="local_pcm16",
                status="ACTIVE",
                consent={"microphone": True, "sample_rate": 16000, "recording_saved": False},
            )
            s.add(row)
            s.commit()
            identifier = row.id
        await socket.send_json({"status": "READY", "session_id": identifier, "recording_saved": False})
        audio, silence, started = bytearray(), 0, time.monotonic()

        async def flush():
            if not audio:
                return
            samples = np.frombuffer(bytes(audio), dtype="<i2").astype(np.float32) / 32768
            result = await asyncio.to_thread(transcribe, samples, model_directory)
            for segment in result.get("segments", []):
                segment["text"] = PII.sub("[REDACTED]", segment["text"])
            result["review_required"] = True
            await socket.send_json(result)
            audio.clear()

        while time.monotonic() - started < 120:
            message = await asyncio.wait_for(socket.receive(), 15)
            if message["type"] == "websocket.disconnect":
                break
            chunk = message.get("bytes")
            if chunk is None:
                if message.get("text") == "stop":
                    await flush()
                    break
                raise ValueError("Expected PCM16 binary frames or stop")
            if len(chunk) > 32000 or len(chunk) % 2:
                raise ValueError("PCM frame exceeds limits")
            speech = voiced(chunk)
            if speech or audio:
                audio.extend(chunk)
            silence = 0 if speech else silence + len(chunk)
            if len(audio) >= 16000 * 2 * 10 or (audio and silence >= 16000):
                await flush()
                silence = 0
        await socket.close()
    except (HTTPException, ValueError, TimeoutError):
        await socket.close(code=1008)
    except WebSocketDisconnect:
        pass
    finally:
        if identifier:
            with Session() as s:
                row = s.get(TranscriptionSession, identifier)
                if row:
                    row.status = "CLOSED"
                    s.commit()
