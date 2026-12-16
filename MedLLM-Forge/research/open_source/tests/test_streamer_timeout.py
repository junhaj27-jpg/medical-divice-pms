from pathlib import Path
import pytest
from scripts.open_source_improvement import load_module


def test_local_timeout_patch():
    path = Path("research/open_source/patches/transformers-4.51.3-streamers.py")
    if not path.exists():
        pytest.skip("Generate the reviewed local patch first")
    module = load_module(path, "local_timeout_patch_test")
    for timeout in (-1, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="timeout must be finite"):
            module.TextIteratorStreamer(object(), timeout=timeout)
    streamer = module.TextIteratorStreamer(object(), timeout=.1)
    streamer.on_finalized_text("synthetic", stream_end=True)
    assert list(streamer) == ["synthetic"]
