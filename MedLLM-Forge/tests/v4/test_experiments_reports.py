import asyncio
import json
from pathlib import Path
import pytest
from llm.experiments.runner import run_experiment, reproduce_experiment, validate_config
from llm.reports.generator import generate_report


def test_actual_snapshot_reproduction_and_safe_dispatch(tmp_path):
    async def run():
        first = await run_experiment("engine_benchmark", {"repeats": 3, "concurrency": 1}, tmp_path)
        assert first["status"] == "VERIFIED"
        directory = Path(first["directory"])
        for name in (
            "manifest.json",
            "environment.json",
            "config.yaml",
            "metrics.json",
            "results.csv",
            "report.md",
        ):
            assert (directory / name).exists()
        second = await reproduce_experiment(directory / "manifest.json", tmp_path)
        assert second["status"] == "VERIFIED" and second["source_matched"]
        assert second["manifest"]["parent_experiment_id"] == first["experiment_id"]
        manifest = first["manifest"] | {"source_tree_sha256": "changed"}
        (directory / "changed.json").write_text(json.dumps(manifest))
        assert (await reproduce_experiment(directory / "changed.json", tmp_path))["status"] == "BLOCKED"
        return first

    result = asyncio.run(run())
    for format in ("markdown", "json", "csv"):
        report = generate_report(result["directory"], format)
        assert Path(report["path"]).is_file()
    markdown = (Path(result["directory"]) / "reports/technical-report.md").read_text(encoding="utf-8")
    assert "15. 결론" in markdown and "미측정" in markdown
    with pytest.raises(ValueError):
        validate_config("shell", {"command": "anything"})
    with pytest.raises(ValueError):
        validate_config("engine_benchmark", {"api_key": "must not store"})


def test_no_credential_environment_capture(tmp_path, monkeypatch):
    monkeypatch.setenv("UNRELATED_API_KEY", "must-not-be-captured")
    from llm.experiments.snapshot import environment_snapshot

    assert "must-not-be-captured" not in json.dumps(environment_snapshot())


def test_optional_document_exports_contain_actual_korean_report(tmp_path):
    import importlib.util
    import zipfile
    if any(importlib.util.find_spec(name) is None for name in ("docx", "reportlab", "pypdf")):
        pytest.skip("Optional document libraries not installed")
    source = tmp_path / "source"
    source.mkdir()
    (source / "manifest.json").write_text(json.dumps({"experiment_id": "synthetic-export-test", "operation": "format_contract", "status": "VERIFIED"}))
    (source / "environment.json").write_text('{"python":"test-runtime","packages":{},"hardware":{}}')
    (source / "metrics.json").write_text('{"status":"VERIFIED","p95_s":0.1}')
    docx = generate_report(source, "docx")
    with zipfile.ZipFile(docx["path"]) as archive:
        assert "15. 결론" in archive.read("word/document.xml").decode()
    if Path("C:/Windows/Fonts/malgun.ttf").is_file():
        from pypdf import PdfReader
        pdf = generate_report(source, "pdf")
        reader = PdfReader(pdf["path"])
        assert len(reader.pages) > 0 and "실험" in reader.pages[0].extract_text()
