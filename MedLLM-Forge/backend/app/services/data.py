import hashlib
import json
import re

PII = re.compile(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}|\b01[016789][- ]?\d{3,4}[- ]?\d{4}\b|\b\d{6}-[1-4]\d{6}\b")


def validate_dataset(raw):
    rows = []
    seen = set()
    duplicates = 0
    for number, line in enumerate(raw.decode("utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict) or not all(
            isinstance(row.get(k), str) and row[k] for k in ("instruction", "input", "output")
        ):
            raise ValueError(f"Line {number}: instruction/input/output strings required")
        if PII.search(json.dumps(row, ensure_ascii=False)):
            raise ValueError(f"Line {number}: possible personal information")
        digest = hashlib.sha256((row["instruction"] + row["input"] + row["output"]).encode()).hexdigest()
        if digest in seen:
            duplicates += 1
            continue
        seen.add(digest)
        rows.append(row)
    if not rows:
        raise ValueError("Dataset is empty")
    return rows, {
        "rows": len(rows),
        "duplicates_removed": duplicates,
        "pii_scan": "heuristic; human review required",
        "synthetic_only": all(r.get("metadata", {}).get("source_type") == "synthetic" for r in rows),
    }
