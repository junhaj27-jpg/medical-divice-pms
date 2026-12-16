import importlib.util
from pathlib import Path
import pytest
from backend.app.services.data import validate_dataset


def test_split_integrity_and_count():
    spec = importlib.util.spec_from_file_location("generator", Path("datasets/generate.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    rows = list(mod.generate())
    assert len(rows) == 1000
    assert len({r["metadata"]["document_id"] for r in rows}) == 1000
    templates = {
        split: {r["metadata"]["template_id"] for r in rows if r["metadata"]["split"] == split}
        for split in ["train", "validation", "test"]
    }
    assert not templates["train"] & templates["test"]
    assert not templates["train"] & templates["validation"]


@pytest.mark.parametrize(
    "raw", [b"{}", b"not json", b"", b'{"instruction":"a","input":"a@b.com","output":"x"}']
)
def test_bad_data(raw):
    with pytest.raises(ValueError):
        validate_dataset(raw)
