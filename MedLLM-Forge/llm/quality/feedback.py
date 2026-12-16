import hashlib
import json
from backend.app.services.data import PII


def curate(rows, heldout_hashes=()):
    accepted, rejected, seen = [], [], set(heldout_hashes)
    for row in rows:
        text = row.get("corrected_answer", "")
        digest = hashlib.sha256(text.strip().encode()).hexdigest()
        reason = None
        if not row.get("expert_approved") or not row.get("reviewer"):
            reason = "EXPERT_APPROVAL_REQUIRED"
        elif not row.get("source") or row.get("quality_verified") is not True:
            reason = "SOURCE_AND_QUALITY_REQUIRED"
        elif not text.strip():
            reason = "EMPTY"
        elif PII.search(json.dumps(row, ensure_ascii=False)):
            reason = "PII"
        elif digest in seen:
            reason = "DUPLICATE_OR_HELDOUT"
        if reason:
            rejected.append({"id": row.get("id"), "reason": reason})
        else:
            seen.add(digest)
            accepted.append({**row, "digest": digest, "status": "TRAINING_CANDIDATE_ONLY"})
    return {"candidates": accepted, "rejected": rejected, "automatic_training": False}
