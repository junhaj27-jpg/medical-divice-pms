import math
import numpy as np


def analyze(baseline, observed, minimum_samples=30, bins=10):
    a, b = np.asarray(baseline, dtype=float), np.asarray(observed, dtype=float)
    if a.ndim != 1 or b.ndim != 1 or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("Finite scalar samples required")
    if minimum_samples < 2 or not 2 <= bins <= 100:
        raise ValueError("Invalid sample/bin limits")
    if min(len(a), len(b)) < minimum_samples:
        return {
            "status": "INSUFFICIENT_DATA",
            "baseline_n": len(a),
            "observed_n": len(b),
            "minimum_samples": minimum_samples,
            "quality_drift": None,
        }
    # Fixed baseline-derived boundaries include overflow; no observations are discarded.
    internal = np.unique(np.quantile(a, np.linspace(0, 1, bins + 1)[1:-1]))
    edges = np.r_[-np.inf, internal, np.inf]
    p = np.histogram(a, edges)[0].astype(float) + 1e-6
    q = np.histogram(b, edges)[0].astype(float) + 1e-6
    p, q = p / p.sum(), q / q.sum()
    middle = (p + q) / 2
    psi = float(np.sum((q - p) * np.log(q / p)))
    jsd = float((np.sum(p * np.log(p / middle)) + np.sum(q * np.log(q / middle))) / 2)
    points = np.sort(np.r_[a, b])
    ks = float(
        np.max(
            np.abs(
                np.searchsorted(np.sort(a), points, side="right") / len(a)
                - np.searchsorted(np.sort(b), points, side="right") / len(b)
            )
        )
    )
    ewma = float(b[0])
    for value in b[1:]:
        ewma = 0.2 * float(value) + 0.8 * ewma
    return {
        "status": "VERIFIED",
        "psi": psi,
        "jsd": jsd,
        "ks_statistic": ks,
        "baseline_mean": float(a.mean()),
        "observed_mean": float(b.mean()),
        "ewma_alpha_0_2": ewma,
        "baseline_n": len(a),
        "observed_n": len(b),
        "distribution_alert": psi >= 0.2 or ks >= 0.2,
        "threshold_provenance": "operator-adjustable heuristic, not calibrated quality evidence",
        "quality_drift": None,
        "action": "review; no automatic retraining or deployment",
    }


def embedding_cosine(reference, observed):
    a, b = np.asarray(reference, dtype=float), np.asarray(observed, dtype=float)
    if a.shape != b.shape or a.ndim != 1 or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("Matching finite embedding vectors required")
    norm = np.linalg.norm(a) * np.linalg.norm(b)
    if norm == 0 or not math.isfinite(float(norm)):
        raise ValueError("Nonzero finite embedding norms required")
    return float(np.dot(a, b) / norm)
