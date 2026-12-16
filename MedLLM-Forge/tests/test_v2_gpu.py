import pytest


@pytest.mark.gpu
def test_vllm_cuda_environment():
    torch = pytest.importorskip("torch")
    if not torch.cuda.is_available():
        pytest.skip("CUDA unavailable: no GPU optimization/speculation/distributed measurement")
    pytest.importorskip("vllm")
    assert torch.cuda.device_count() >= 1
