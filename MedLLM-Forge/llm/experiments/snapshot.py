import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
EXCLUDED = {
    ".git",
    "node_modules",
    "artifacts",
    "dist",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
}


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    ).hexdigest()


def source_snapshot():
    hasher = hashlib.sha256()
    for directory, children, names in os.walk(ROOT):
        children[:] = sorted(name for name in children if name not in EXCLUDED)
        for name in sorted(names):
            path = Path(directory) / name
            if path.is_symlink() or path.suffix not in {".py", ".ts", ".tsx", ".json", ".yaml", ".yml"}:
                continue
            if path.stat().st_size > 2 * 1024 * 1024:
                continue
            hasher.update(path.relative_to(ROOT).as_posix().encode())
            hasher.update(path.read_bytes())

    def git(*args):
        result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=10)
        return result.stdout.strip() if result.returncode == 0 else None

    return {
        "git_commit": git("rev-parse", "HEAD"),
        "source_tree_sha256": hasher.hexdigest(),
        "working_tree_dirty": bool(git("status", "--porcelain")),
        "scope": "bounded source/config extensions; artifacts, dependencies and environment files excluded",
    }


def environment_snapshot():
    import psutil

    packages = {}
    for name in ("torch", "transformers", "vllm", "peft", "trl", "numpy", "psutil"):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    devices, cuda, threads = [], None, None
    if packages["torch"]:
        import torch

        cuda, threads = torch.version.cuda, torch.get_num_threads()
        if torch.cuda.is_available():
            devices = [
                {
                    "index": i,
                    "name": torch.cuda.get_device_name(i),
                    "memory_bytes": torch.cuda.get_device_properties(i).total_memory,
                    "capability": list(torch.cuda.get_device_capability(i)),
                }
                for i in range(torch.cuda.device_count())
            ]
    hardware = {
        "cpu": platform.processor(),
        "machine": platform.machine(),
        "physical_cores": psutil.cpu_count(logical=False),
        "logical_cores": psutil.cpu_count(),
        "ram_total_bytes": psutil.virtual_memory().total,
        "gpus": devices,
        "cuda": cuda,
        "cpu_threads": threads,
        "platform": platform.platform(),
    }
    return {
        "python": platform.python_version(),
        "python_executable": sys.executable,
        "packages": packages,
        "hardware": hardware,
        "hardware_fingerprint": digest(hardware),
        "thread_configuration": {
            name: os.environ.get(name) for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS")
        },
        "environment_capture": "allowlist only; no API keys, tokens or full environment",
    }
