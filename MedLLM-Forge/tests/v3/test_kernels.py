import importlib.util
import pytest
import torch
from kernels import reference


@pytest.mark.parametrize("width", [1, 17, 127, 256])
def test_reference_boundaries(width):
    x, y = torch.randn(3, width), torch.randn(3, width)
    torch.testing.assert_close(reference.vector_add(x, y), x + y)
    torch.testing.assert_close(reference.matmul(x, y.T), x @ y.T)
    torch.testing.assert_close(reference.softmax(x).sum(-1), torch.ones(3))
    assert torch.isfinite(reference.rmsnorm(x, torch.ones(width))).all()
    torch.testing.assert_close(reference.swiglu(x, y), torch.nn.functional.silu(x) * y)
    stable = reference.softmax(torch.tensor([[10000.0, -10000.0, 0.0]]))
    torch.testing.assert_close(stable, torch.tensor([[1.0, 0.0, 0.0]]))


@pytest.mark.gpu
def test_triton_correctness_and_cuda_events():
    if not torch.cuda.is_available() or importlib.util.find_spec("triton") is None:
        pytest.skip("CUDA/Triton unavailable")
    from kernels import triton_ops

    x, y = torch.randn(3, 127, device="cuda"), torch.randn(3, 127, device="cuda")
    operations = [
        (triton_ops.vector_add, reference.vector_add, (x, y)),
        (triton_ops.swiglu, reference.swiglu, (x, y)),
        (triton_ops.softmax, reference.softmax, (x,)),
        (triton_ops.rmsnorm, reference.rmsnorm, (x, torch.ones(127, device="cuda"))),
        (triton_ops.matmul, reference.matmul, (x, y.T.contiguous())),
    ]
    r = torch.randn(1, 2, 7, 16, device="cuda")
    operations.append((triton_ops.rope, reference.rope, (r, torch.arange(7, device="cuda"))))
    for kernel, expected, args in operations:
        kernel(*args)  # compile/warmup excluded
        start, end = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
        start.record()
        output = kernel(*args)
        end.record()
        torch.cuda.synchronize()
        assert start.elapsed_time(end) >= 0
        torch.testing.assert_close(output, expected(*args), atol=2e-4, rtol=2e-4)
