"""Allowlisted HF downloads, immutable commit resolution and LFS SHA256 verification."""

import hashlib
import json
import shutil
from pathlib import Path

ALLOWED = {"Qwen/Qwen2.5-0.5B-Instruct": "apache-2.0"}


def download(repository, revision, destination):
    if repository not in ALLOWED:
        raise ValueError("Repository license/access review required")
    from huggingface_hub import HfApi, snapshot_download

    info = HfApi().model_info(repository, revision=revision, files_metadata=True)
    weights = [f for f in info.siblings if f.rfilename.endswith(".safetensors")]
    if not weights:
        raise ValueError("No safetensors weights available; conversion/remote code prohibited")
    required = sum(f.size or 0 for f in weights)
    target = Path(destination)
    target.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(target).free < required + 256 * 1024**2:
        raise OSError(f"Insufficient disk space: need {required + 256 * 1024**2} bytes including reserve")
    snapshot_download(
        repository,
        revision=info.sha,
        local_dir=target,
        allow_patterns=["*.safetensors", "*.json", "*.txt", "*.model"],
        ignore_patterns=["*.bin", "*.py"],
    )
    manifest = {"repository": repository, "commit": info.sha, "license": ALLOWED[repository], "files": {}}
    for item in weights:
        file = target / item.rfilename
        digest = hashlib.file_digest(file.open("rb"), "sha256").hexdigest()
        expected = item.lfs.sha256 if item.lfs else None
        if expected and digest != expected:
            raise ValueError("Model integrity check failed")
        manifest["files"][item.rfilename] = {
            "sha256": digest,
            "size": file.stat().st_size,
            "remote_sha_verified": bool(expected),
        }
    (target / "forge-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
