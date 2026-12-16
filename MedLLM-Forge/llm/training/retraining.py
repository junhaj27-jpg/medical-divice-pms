"""Offline Tiny retraining candidate pipeline; production promotion stays human-gated."""

import hashlib
import json
from pathlib import Path
import torch
from llm.quality.feedback import curate
from llm.custom_model import ByteTokenizer, MiniTransformer
from llm.custom_model.trainer import train_tiny
from llm.custom_model.checkpoint import load_checkpoint
from llm.custom_model.evaluation import evaluate
from llm.custom_model.generation import generate
from llm.evaluation.regression import run_regression


def text_hash(text):
    return hashlib.sha256(text.strip().encode()).hexdigest()


def run_pipeline(rows, golden_cases, output_directory, steps=10, baseline_p95=None):
    directory = Path(output_directory)
    if directory.exists():
        raise ValueError("Candidate output directory must be new")
    if len(rows) < 5 or not golden_cases:
        raise ValueError("At least five reviewed examples and fixed golden cases required")
    # Group identities and exact answer hashes prevent heldout material entering training.
    heldout = {text_hash(c["input"]) for c in golden_cases} | {
        text_hash(json.dumps(c["expected"], sort_keys=True, ensure_ascii=False)) for c in golden_cases
    }
    curated = curate(rows, heldout)
    if curated["rejected"]:
        raise ValueError("All snapshot rows must pass approval, PII, dedup and heldout checks")
    candidates = curated["candidates"]
    groups = {r.get("source_group", r["source"]) for r in candidates}
    if len(groups) < 3:
        raise ValueError("At least three source groups for independent train/validation/test required")
    groups = sorted(groups)
    validation_group, test_group = groups[-2:]
    splits = {"train": [], "validation": [], "test": []}
    for row in candidates:
        group = row.get("source_group", row["source"])
        split = "validation" if group == validation_group else "test" if group == test_group else "train"
        splits[split].append(row["corrected_answer"])
    tokenizer = ByteTokenizer()
    if any(len(tokenizer.encode(text, eos=True)) > 128 for values in splits.values() for text in values):
        raise ValueError("Tiny demonstration requires rows within 128 byte tokens")
    directory.mkdir(parents=True)
    snapshot = {"rows": candidates, "splits": splits, "golden_hashes": sorted(heldout)}
    snapshot_text = json.dumps(snapshot, sort_keys=True, ensure_ascii=False)
    (directory / "snapshot.json").write_text(snapshot_text, encoding="utf-8")
    with torch.random.fork_rng():
        torch.manual_seed(7)
        baseline = MiniTransformer().eval()

    def metrics(model, texts):
        return [evaluate(model, torch.tensor([tokenizer.encode(text, eos=True)])) for text in texts]

    before = metrics(baseline, splits["validation"])
    trained = train_tiny(splits["train"], directory / "candidate.pt", steps=steps)
    candidate, _ = load_checkpoint(directory / "candidate.pt")
    candidate.eval()
    after = metrics(candidate, splits["validation"])

    def predict(prompt):
        ids = tokenizer.encode(prompt)
        if len(ids) >= 128:
            raise ValueError("Golden prompt exceeds Tiny context")
        return tokenizer.decode(
            list(generate(candidate, torch.tensor([ids]), max_new_tokens=min(32, 128 - len(ids))))
        )

    regression = run_regression(golden_cases, predict, baseline_p95)
    report = {
        "status": "VERIFIED",
        "scope": "educational Tiny CPU candidate pipeline",
        "snapshot_sha256": hashlib.sha256(snapshot_text.encode()).hexdigest(),
        "split_counts": {key: len(value) for key, value in splits.items()},
        "training": trained,
        "validation_before": before,
        "validation_after": after,
        "heldout_test": metrics(candidate, splits["test"]),
        "golden_regression": regression,
        "candidate_status": regression["promotion"],
        "deployment_performed": False,
        "approval_required": True,
        "pretrained": False,
    }
    (directory / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
