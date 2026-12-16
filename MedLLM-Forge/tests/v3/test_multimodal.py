import numpy as np
import pytest
from multimodal.document import extract
from multimodal.extraction import review_document
from multimodal.audio import voiced, transcribe


def test_document_sources_tables_and_rights(tmp_path):
    path = tmp_path / "synthetic.csv"
    path.write_text("id,status\nCAPA-1,pending review\n", encoding="utf-8")
    with pytest.raises(ValueError):
        extract(path)
    output = extract(path, rights_confirmed=True)
    assert output.status == "VERIFIED" and output.sources[0].page == 1
    assert output.tables[0]["rows"][1] == ["CAPA-1", "pending review"]
    assert review_document(output)["review_required"]


def test_vad_and_offline_model_block():
    assert not voiced(bytes(640))
    assert voiced((np.ones(320, dtype=np.int16) * 10000).tobytes())
    assert transcribe(np.zeros(160), None)["status"] == "BLOCKED"
