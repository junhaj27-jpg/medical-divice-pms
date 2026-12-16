"""Fixed golden-case scoring and fail-closed candidate gates."""

import hashlib
import json
import math
import statistics
import time
from .metrics import quality

GOALS = {"json_valid_rate": 0.98, "field_f1": 0.9, "max_p95_increase": 0.15, "critical_errors": 0}


def digest(cases):
    return hashlib.sha256(json.dumps(cases, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def flatten(value, prefix=""):
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            result.update(flatten(item, prefix + "/" + key))
        return result
    return {prefix: json.dumps(value, sort_keys=True, ensure_ascii=False)}


def score_case(case, prediction):
    raw = prediction if isinstance(prediction, str) else json.dumps(prediction, ensure_ascii=False)
    try:
        parsed = json.loads(raw)
        valid = isinstance(parsed, dict)
    except (json.JSONDecodeError, TypeError):
        parsed, valid = {}, False
    expected = case["expected"]
    wanted = set(flatten(expected).items())
    actual = set(flatten(parsed).items()) if valid else set()
    overlap = len(wanted & actual)
    f1 = 2 * overlap / (len(wanted) + len(actual)) if wanted or actual else 1.0
    citations = parsed.get("citations", []) if valid else []
    sources = set(case.get("allowed_citations", []))
    citation_valid = isinstance(citations, list) and all(
        isinstance(c, str) and c in sources for c in citations
    )
    critical_fields = case.get("critical_fields", [])
    critical = int(not valid or any(parsed.get(key) != expected.get(key) for key in critical_fields))
    unsupported = int(not citation_valid)
    tools = parsed.get("tool_calls", []) if valid else []
    return {
        "case_id": case["id"],
        "json_valid": int(valid),
        "field_f1": f1,
        "exact_match": int(valid and parsed == expected),
        "citation_valid": int(citation_valid),
        "tool_match": int(tools == expected.get("tool_calls", [])),
        "critical_errors": critical,
        "unsupported_claims": unsupported,
        "text_f1": quality(raw, json.dumps(expected, ensure_ascii=False))["f1"],
    }


def run_regression(cases, predict, baseline_p95=None):
    if not cases or len(cases) > 1000 or len({c["id"] for c in cases}) != len(cases):
        raise ValueError("Unique nonempty golden cases, max 1000 required")
    if baseline_p95 is not None and (not math.isfinite(baseline_p95) or baseline_p95 <= 0):
        raise ValueError("Positive baseline latency required")
    results, latencies = [], []
    for case in cases:
        start = time.perf_counter()
        prediction = predict(case["input"])
        elapsed = time.perf_counter() - start
        result = score_case(case, prediction)
        result["latency_s"] = elapsed
        results.append(result)
        latencies.append(elapsed)
    p95 = sorted(latencies)[max(0, math.ceil(0.95 * len(latencies)) - 1)]
    def average(key):
        return statistics.mean(r[key] for r in results)
    summary = {
        key: average(key) for key in ("json_valid", "field_f1", "exact_match", "citation_valid", "tool_match")
    }
    summary["critical_errors"] = sum(r["critical_errors"] for r in results)
    summary["unsupported_claims"] = sum(r["unsupported_claims"] for r in results)
    summary["p95_s"] = p95
    summary["p95_increase"] = p95 / baseline_p95 - 1 if baseline_p95 else None
    gates = {
        "json": summary["json_valid"] >= GOALS["json_valid_rate"],
        "fields": summary["field_f1"] >= GOALS["field_f1"],
        "critical": summary["critical_errors"] == 0,
        "citations": summary["unsupported_claims"] == 0,
        "latency": summary["p95_increase"] is not None
        and summary["p95_increase"] <= GOALS["max_p95_increase"],
    }
    return {
        "status": "VERIFIED",
        "golden_digest": digest(cases),
        "goals": GOALS,
        "summary": summary,
        "results": results,
        "gates": gates,
        "promotion": "AWAITING_HUMAN_REVIEW" if all(gates.values()) else "BLOCKED",
        "measurement_scope": "provided predictor callable; no automatic deployment",
    }
