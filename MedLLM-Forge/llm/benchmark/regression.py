import json
import math
from pathlib import Path
import statistics

CONDITIONS = (
    "model_revision",
    "tokenizer_revision",
    "hardware_fingerprint",
    "dataset_hash",
    "input_length",
    "generation_config",
    "repeats",
    "backend",
    "precision",
)


def check_regression(baseline, candidate, thresholds=None):
    if thresholds is None:
        thresholds = json.loads((Path(__file__).parent / "config/regression.json").read_text())
    for field in CONDITIONS:
        if field not in baseline or field not in candidate or baseline[field] != candidate[field]:
            return {
                "status": "INCONCLUSIVE",
                "reason": "Missing or different comparison condition",
                "field": field,
            }
    for name, report in (("baseline", baseline), ("candidate", candidate)):
        samples = report.get("latency_samples_s", [])
        if len(samples) < thresholds["minimum_samples"]:
            return {"status": "INCONCLUSIVE", "reason": "Insufficient samples", "report": name}
        if any(not isinstance(v, (float, int)) or not math.isfinite(v) or v <= 0 for v in samples):
            raise ValueError("Finite positive latency samples required")
        variation = statistics.stdev(samples) / statistics.mean(samples)
        if variation > thresholds["maximum_coefficient_of_variation"]:
            return {
                "status": "INCONCLUSIVE",
                "reason": "High measurement variability",
                "report": name,
                "coefficient_of_variation": variation,
            }

    def p95(report):
        samples = sorted(report["latency_samples_s"])
        return samples[math.ceil(0.95 * len(samples)) - 1]

    comparisons = {"p95_latency_increase": p95(candidate) / p95(baseline) - 1}
    specifications = {
        "throughput_decrease": ("throughput", -1),
        "memory_increase": ("memory_bytes", 1),
        "quality_decrease": ("quality", -1),
        "error_rate_increase": ("error_rate", 0),
    }
    missing = []
    for metric, (field, direction) in specifications.items():
        a, b = baseline.get(field), candidate.get(field)
        if a is None or b is None:
            missing.append(field)
            continue
        if any(not isinstance(v, (float, int)) or not math.isfinite(v) or v < 0 for v in (a, b)):
            raise ValueError("Finite nonnegative performance metrics required")
        if field in ("quality", "error_rate"):
            comparisons[metric] = (a - b) if direction == -1 else (b - a)
        elif a > 0:
            comparisons[metric] = (b / a - 1) * direction
        elif b == 0:
            comparisons[metric] = 0
        else:
            missing.append(field)
    failed = [metric for metric, value in comparisons.items() if value > thresholds[metric]]
    return {
        "status": "FAILED" if failed else "INCONCLUSIVE" if missing else "VERIFIED",
        "regression_detected": bool(failed),
        "failed_gates": failed,
        "unmeasured_metrics": missing,
        "changes": comparisons,
        "thresholds": thresholds,
        "promotion": "BLOCKED" if failed or missing else "AWAITING_HUMAN_REVIEW",
    }
