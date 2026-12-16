import importlib.metadata
import importlib.util
import platform
import shutil
from backend.app.services.gpu import gpu_status


def detect_hardware():
    result = {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "cuda_available": False,
        "cuda_runtime": None,
        "devices": [],
        "vllm_version": None,
        "mode": "measured",
        "nvml": gpu_status(),
    }
    try:
        import torch

        result["torch_version"] = torch.__version__
        result["cuda_available"] = torch.cuda.is_available()
        result["cuda_runtime"] = torch.version.cuda
        for i in range(torch.cuda.device_count()):
            p = torch.cuda.get_device_properties(i)
            free, total = torch.cuda.mem_get_info(i)
            result["devices"].append(
                {
                    "index": i,
                    "name": p.name,
                    "compute_capability": [p.major, p.minor],
                    "total_bytes": total,
                    "free_bytes": free,
                    "bf16": p.major >= 8,
                    "fp8_hardware_candidate": p.major >= 9,
                    "architecture": f"sm_{p.major}{p.minor}",
                }
            )
    except ImportError:
        result["torch_version"] = None
    try:
        result["vllm_version"] = importlib.metadata.version("vllm")
    except importlib.metadata.PackageNotFoundError:
        pass
    result["disk_free_bytes"] = shutil.disk_usage(".").free
    result["docker"] = shutil.which("docker")
    result["gpu_count"] = len(result["devices"])
    result["limitations"] = [
        "Hardware capability alone does not prove model/kernel quantization support",
        "Intel/AMD devices are not CUDA devices in this implementation",
    ]
    return result


def installed_source():
    spec = importlib.util.find_spec("vllm")
    if spec is None:
        return {"status": "BLOCKED", "reason": "vLLM not installed; installed source cannot be inspected"}
    from pathlib import Path

    root = Path(spec.origin).parent
    files = [
        "core/scheduler.py",
        "core/block_manager.py",
        "v1/core/scheduler.py",
        "v1/core/kv_cache_manager.py",
        "engine/metrics.py",
        "v1/metrics/loggers.py",
        "worker/worker.py",
        "executor/gpu_executor.py",
    ]
    import hashlib

    return {
        "status": "VERIFIED",
        "version": importlib.metadata.version("vllm"),
        "root": str(root),
        "files": [
            {"path": f, "sha256": hashlib.sha256((root / f).read_bytes()).hexdigest()}
            for f in files
            if (root / f).is_file()
        ],
    }
