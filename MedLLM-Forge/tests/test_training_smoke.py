import json
import os
from pathlib import Path
import pytest


@pytest.mark.skipif(
    os.getenv("FORGE_RUN_TRAINING_SMOKE") != "1", reason="Explicit real ML smoke test opt-in required"
)
def test_real_tiny_model_training_and_streaming():
    import asyncio
    from scripts.offline_model_smoke import main

    asyncio.run(main())
    report = json.loads(Path("artifacts/fixture-training.json").read_text())
    assert report["status"] == "COMPLETED"
    assert report["metrics"]["train_loss"] > 0
    assert Path(report["artifact"], "adapter_model.safetensors").is_file()


@pytest.mark.gpu
def test_cuda_capability():
    torch = pytest.importorskip("torch")
    if not torch.cuda.is_available():
        pytest.skip("CUDA GPU not available")
    assert torch.cuda.get_device_properties(0).total_memory > 0
