import hashlib
from backend.app.services.data import PII


def record_metadata(request, include_text=False):
    approved = request.get("source") == "synthetic" or request.get("approved_deidentified") is True
    if not approved or PII.search(request.get("prompt", "")):
        raise ValueError("Only synthetic or approved deidentified, non-PII workloads allowed")
    result = {
        "id": request["id"],
        "scenario": request["scenario"],
        "prompt_sha256": hashlib.sha256(request["prompt"].encode()).hexdigest(),
        "max_new_tokens": request["max_new_tokens"],
        "source": request.get("source"),
    }
    if include_text:
        result["prompt"] = request["prompt"]
    return result
