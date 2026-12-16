def validate_speculative(target, draft, num_tokens, capabilities):
    reasons = []
    if not 1 <= num_tokens <= 16:
        reasons.append("Draft tokens must be 1..16")
    if target.get("tokenizer_sha256") != draft.get("tokenizer_sha256") or not target.get("tokenizer_sha256"):
        reasons.append("Exact tokenizer mapping identity required")
    if target.get("vocab_size") != draft.get("vocab_size"):
        reasons.append("Vocabulary size mismatch")
    if not capabilities.get("speculative_decoding", False):
        reasons.append("Installed version/model backend support unverified")
    return {
        "valid": not reasons,
        "status": "IMPLEMENTED" if not reasons else "SKIPPED",
        "reasons": reasons,
        "acceptance_rate": None,
        "speedup": None,
    }
