import csv
import importlib.util
import io
from pathlib import Path
from multimodal.validation import DocumentExtraction, SourceBox


def extract(path, rights_confirmed=False):
    if not rights_confirmed:
        raise ValueError("Confirm synthetic or authorized source rights")
    path = Path(path)
    if path.stat().st_size > 10 * 1024 * 1024:
        raise ValueError("Maximum document size is 10 MB")
    suffix = path.suffix.lower()
    if suffix in {".png", ".jpg", ".jpeg", ".tiff"}:
        from multimodal.ocr import extract_image

        return extract_image(path)
    if suffix == ".pdf":
        if importlib.util.find_spec("pypdf") is None:
            return DocumentExtraction(status="BLOCKED", engine="pypdf_local", reason="Install optional pypdf")
        from pypdf import PdfReader

        reader = PdfReader(path)
        if len(reader.pages) > 50:
            raise ValueError("PDF limited to 50 pages")
        sources = [SourceBox(page=i + 1, text=p.extract_text() or "") for i, p in enumerate(reader.pages)]
        if not any(s.text.strip() for s in sources):
            return DocumentExtraction(
                status="BLOCKED",
                engine="pypdf_local",
                reason="Scanned PDF requires a local rasterizer and OCR",
            )
        return DocumentExtraction(status="VERIFIED", engine="pypdf_local", sources=sources)
    if suffix in {".txt", ".md", ".csv"}:
        text = path.read_text(encoding="utf-8-sig")
        tables = [{"source_page": 1, "rows": list(csv.reader(io.StringIO(text)))}] if suffix == ".csv" else []
        return DocumentExtraction(
            status="VERIFIED", engine="local_text", sources=[SourceBox(page=1, text=text)], tables=tables
        )
    raise ValueError("Unsupported document type")
