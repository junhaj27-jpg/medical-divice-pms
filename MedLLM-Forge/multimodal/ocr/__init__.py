import csv
import io
from pathlib import Path
import shutil
import subprocess
from multimodal.validation import DocumentExtraction, SourceBox


def extract_image(path, language="eng"):
    executable = shutil.which("tesseract")
    if not executable:
        return DocumentExtraction(
            status="BLOCKED", engine="tesseract_local", reason="Install local Tesseract and language data"
        )
    if language not in {"eng", "kor", "kor+eng"}:
        raise ValueError("Unsupported OCR language")
    path = Path(path).resolve(strict=True)
    result = subprocess.run(
        [executable, str(path), "stdout", "-l", language, "tsv"], capture_output=True, timeout=60, check=True
    )
    sources = []
    for row in csv.DictReader(io.StringIO(result.stdout.decode("utf-8")), delimiter="\t"):
        if not row.get("text", "").strip() or float(row["conf"]) < 0:
            continue
        left, top, width, height = (float(row[k]) for k in ("left", "top", "width", "height"))
        sources.append(
            SourceBox(
                page=int(row["page_num"]),
                text=row["text"],
                box=(left, top, left + width, top + height),
                confidence=min(1, float(row["conf"]) / 100),
            )
        )
    return DocumentExtraction(status="VERIFIED", engine="tesseract_local", sources=sources)
