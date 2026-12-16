import importlib.util
from pathlib import Path
import numpy as np


def voiced(pcm16, threshold=0.015):
    samples = np.frombuffer(pcm16, dtype="<i2").astype(np.float32) / 32768
    return bool(samples.size and np.sqrt(np.mean(samples * samples)) >= threshold)


def transcribe(samples, model_directory):
    if not model_directory or not Path(model_directory).is_dir():
        return {"status": "BLOCKED", "reason": "Provide an existing local faster-whisper model directory"}
    if importlib.util.find_spec("faster_whisper") is None:
        return {"status": "BLOCKED", "reason": "Install optional faster-whisper dependency"}
    if len(samples) > 16000 * 120 or not np.isfinite(samples).all():
        raise ValueError("Finite 16 kHz mono audio of at most 120 seconds required")
    from faster_whisper import WhisperModel

    model = WhisperModel(
        str(Path(model_directory).resolve()), device="cpu", compute_type="int8", local_files_only=True
    )
    segments, info = model.transcribe(np.asarray(samples, dtype=np.float32), vad_filter=True)
    return {
        "status": "VERIFIED",
        "engine": "faster_whisper_local",
        "language": info.language,
        "segments": [{"start": s.start, "end": s.end, "text": s.text} for s in segments],
        "recording_saved": False,
    }
