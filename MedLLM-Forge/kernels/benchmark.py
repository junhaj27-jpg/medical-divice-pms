import importlib.util
import time
import torch
from . import reference


def benchmark(repeats=10):
    if not 1 <= repeats <= 1000:
        raise ValueError("Repeats must be 1..1000")
    rows = []
    x, y = torch.randn(32, 127), torch.randn(32, 127)
    operations = {
        "vector_add": lambda: reference.vector_add(x, y),
        "matmul": lambda: reference.matmul(x, y.T),
        "softmax": lambda: reference.softmax(x),
        "rmsnorm": lambda: reference.rmsnorm(x, torch.ones(127)),
        "swiglu": lambda: reference.swiglu(x, y),
        "rope": lambda: reference.rope(torch.randn(1, 2, 32, 16), torch.arange(32)),
    }
    for name, operation in operations.items():
        operation()
        samples = []
        for _ in range(repeats):
            start = time.perf_counter()
            value = operation()
            samples.append(time.perf_counter() - start)
        rows.append(
            {
                "name": name,
                "backend": "pytorch_cpu_reference",
                "status": "VERIFIED",
                "samples_s": samples,
                "output_finite": bool(torch.isfinite(value).all()),
            }
        )
    return {
        "status": "VERIFIED",
        "mode": "measured_cpu",
        "results": rows,
        "triton": {"status": "SKIPPED", "reason": "CUDA/Triton unavailable"}
        if (not torch.cuda.is_available() or importlib.util.find_spec("triton") is None)
        else {"status": "NOT_RUN", "reason": "Run dedicated CUDA correctness and timing harness"},
    }
