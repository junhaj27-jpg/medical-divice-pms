import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import uuid
from backend.app.services.data import PII
from .snapshot import digest, source_snapshot, environment_snapshot

CONFIG_FIELDS = {
    "engine_benchmark": {"repeats", "concurrency"},
    "compression": {"method", "ratios"},
    "context": {"lengths", "methods", "max_chunks"},
    "hybrid": {"mode", "ram_budget_bytes", "gpu_budget_bytes", "block_devices"},
    "memory": {"repeats", "scenario"},
    "replay": {"count", "concurrency", "pattern", "scenarios"},
    "source": {"target", "max_files"},
    "fault": set(),
    "training_tiny": {"texts", "steps"},
}


def validate_config(operation, config):
    if (
        operation not in CONFIG_FIELDS
        or not isinstance(config, dict)
        or set(config) - CONFIG_FIELDS[operation]
    ):
        raise ValueError("Only allowlisted experiment operations and configuration fields are executable")
    raw = json.dumps(config, ensure_ascii=False, allow_nan=False)
    if len(raw) > 64000 or PII.search(raw):
        raise ValueError("Bounded synthetic, non-PII configuration required")
    if re.search(r'"(?:api_key|password|secret|authorization|credentials)"\s*:', raw, re.I):
        raise ValueError("Credentials cannot be stored in an experiment manifest")

    def bounded(name, default, minimum, maximum):
        value = config.get(name, default)
        if type(value) is not int or not minimum <= value <= maximum:
            raise ValueError(f"{name} must be an integer in {minimum}..{maximum}")

    if operation == "engine_benchmark":
        bounded("repeats", 5, 3, 30)
        bounded("concurrency", 2, 1, 8)
    elif operation == "compression":
        if config.get("method", "magnitude") not in {
            "magnitude",
            "structured",
            "fp32",
            "fp16",
            "bf16",
            "int8",
            "int4",
            "dynamic_int8",
        }:
            raise ValueError("Unsupported compression method")
        ratios = config.get("ratios", [0, 0.1, 0.2, 0.3, 0.4, 0.5])
        if (
            not isinstance(ratios, list)
            or not 1 <= len(ratios) <= 6
            or any(
                not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 <= v <= 0.5 for v in ratios
            )
        ):
            raise ValueError("Use 1..6 finite pruning ratios in 0..0.5")
    elif operation == "context":
        bounded("max_chunks", 16, 1, 128)
        lengths = config.get("lengths", [512, 1024])
        if (
            not isinstance(lengths, list)
            or not 1 <= len(lengths) <= 7
            or any(v not in {512, 1024, 2048, 4096, 8192, 16384, 32768} for v in lengths)
        ):
            raise ValueError("Use bounded supported synthetic context lengths")
        methods = config.get("methods", ["full", "rag"])
        if (
            not isinstance(methods, list)
            or not 1 <= len(methods) <= 5
            or not set(methods) <= {"full", "sliding", "chunked", "hierarchical", "rag"}
        ):
            raise ValueError("Unknown context method")
    elif operation == "memory":
        bounded("repeats", 10, 10, 30)
        if config.get("scenario", "load_unload") not in {
            "load_unload",
            "inference",
            "cancel",
            "timeout",
            "exception",
        }:
            raise ValueError("Unknown isolated memory scenario")
    elif operation == "source":
        bounded("max_files", 50, 1, 200)
        if config.get("target", "mini_transformer") not in {
            "mini_transformer",
            "backend",
            "transformers",
            "peft",
            "trl",
            "vllm",
        }:
            raise ValueError("Source target must be an installed allowlisted package or the project")
    elif operation == "replay":
        bounded("count", 6, 1, 100)
        if config.get("concurrency", 1) not in {1, 2, 5, 10, 20, 30, 50}:
            raise ValueError("Unknown replay concurrency level")
    elif operation == "hybrid":
        bounded("ram_budget_bytes", 1024**3, 1, 4 * 1024**3)
        bounded("gpu_budget_bytes", 64 * 1024**2, 1, 4 * 1024**3)
        if config.get("mode", "cpu") not in {"cpu", "gpu", "layer_map", "weight_offload"}:
            raise ValueError("Unsupported own-model placement mode")
    elif operation == "training_tiny":
        bounded("steps", 10, 1, 200)
        texts = config.get("texts")
        if (
            not isinstance(texts, list)
            or not 1 <= len(texts) <= 32
            or any(
                not isinstance(text, str) or not text.strip() or len(text.encode()) > 126 for text in texts
            )
        ):
            raise ValueError("Use 1..32 short synthetic training rows")


def flatten_metrics(value, prefix="", depth=0):
    rows = []
    if isinstance(value, dict):
        for key, item in value.items():
            path = f"{prefix}.{key}" if prefix else key
            if isinstance(item, (int, float, bool)) or item is None:
                rows.append({"metric": path, "value": item})
            elif isinstance(item, dict) and depth < 4:
                rows.extend(flatten_metrics(item, path, depth + 1))
            elif isinstance(item, list) and depth < 3 and key in {"samples", "results", "history"}:
                for index, child in enumerate(item[:100]):
                    rows.extend(flatten_metrics(child, f"{path}[{index}]", depth + 1))
    return rows


async def dispatch(operation, config, directory):
    if operation == "engine_benchmark":
        from llm.inference_engine.benchmark import benchmark

        return await benchmark(**config)
    if operation == "compression":
        from llm.compression.lab import compression_experiment

        return compression_experiment(directory / "raw", **config)
    if operation == "context":
        from llm.context.lab import evaluate_context

        return await evaluate_context(**config)
    if operation == "hybrid":
        from llm.hybrid.lab import evaluate_hybrid

        config = {**config}
        if "block_devices" in config:
            config["block_devices"] = {int(key): value for key, value in config["block_devices"].items()}
        return await evaluate_hybrid(**config)
    if operation == "memory":
        from llm.monitoring.memory import run_memory_analysis

        return await run_memory_analysis(directory / "raw", **config)
    if operation == "replay":
        from llm.inference_engine import CustomInferenceEngine
        from benchmark.replay import generate_workload, run_replay

        workload = generate_workload(config.get("count", 6), tuple(config.get("scenarios", ["A", "F"])))
        engine = CustomInferenceEngine()
        await engine.load_model()
        try:
            result = await run_replay(
                workload, engine, config.get("concurrency", 1), config.get("pattern", "constant")
            )
            result["dataset_hash"] = digest(workload)
            return result
        finally:
            await engine.unload_model()
    if operation == "source":
        from llm.research.source_analyzer import analyze

        return analyze(**config)
    if operation == "fault":
        from llm.fault_tolerance.lab import run_fault_lab

        return await run_fault_lab(directory / "raw")
    if operation == "training_tiny":
        from llm.custom_model.trainer import train_tiny

        return train_tiny(config["texts"], directory / "raw" / "checkpoint.pt", steps=config.get("steps", 10))
    raise ValueError("Unsupported experiment")


async def run_experiment(operation, config, base_directory="artifacts/v4/experiments", parent_id=None):
    validate_config(operation, config)
    identifier = uuid.uuid4().hex
    directory = Path(base_directory) / identifier
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "logs").mkdir()
    (directory / "figures").mkdir()
    source, environment = source_snapshot(), environment_snapshot()
    manifest = {
        "experiment_id": identifier,
        "parent_experiment_id": parent_id,
        "operation": operation,
        "created_at": datetime.now(timezone.utc).isoformat(),
        **source,
        "environment_fingerprint": digest(environment),
        "hardware_fingerprint": environment["hardware_fingerprint"],
        "dataset_hash": digest(
            {"operation": operation, "config": config, "source_tree": source["source_tree_sha256"]}
        ),
        "dataset_hash_kind": "deterministic synthetic recipe and source; overridden by concrete workload hash when exposed",
        "model_revision": None,
        "tokenizer_revision": "byte-tokenizer-v1" if operation not in {"source", "fault"} else None,
        "prompt_version": "source-tree-bound synthetic template",
        "random_seed": 7,
        "generation_config": None,
        "training_config": config if operation == "training_tiny" else None,
        "config": config,
        "execution_command": ["medllm", "experiment", "reproduce", "manifest.json"],
        "credential_capture": False,
        "status": "RUNNING",
    }
    (directory / "environment.json").write_text(json.dumps(environment, indent=2), encoding="utf-8")
    # JSON is a valid YAML 1.2 document, avoiding a second config serialization.
    (directory / "config.yaml").write_text(json.dumps(config, indent=2), encoding="utf-8")
    try:
        metrics = await dispatch(operation, config, directory)
        if operation == "engine_benchmark":
            metrics["hardware_fingerprint"] = environment["hardware_fingerprint"]
            metrics["throughput"] = metrics["tokens_per_second"]
            metrics["throughput_unit"] = "output_tokens_per_second"
        manifest["status"] = metrics.get("status", "VERIFIED")
        manifest["model_revision"] = metrics.get("model_revision")
        manifest["generation_config"] = metrics.get("generation_config")
        if metrics.get("dataset_hash"):
            manifest["dataset_hash"], manifest["dataset_hash_kind"] = (
                metrics["dataset_hash"],
                "concrete synthetic workload JSON SHA256",
            )
    except Exception as exc:
        metrics = {
            "status": "FAILED",
            "error_type": type(exc).__name__,
            "reason": "Experiment failed; inspect allowlisted config and dependencies",
        }
        manifest["status"] = "FAILED"
    (directory / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (directory / "metrics.json").write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    with (directory / "results.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["metric", "value"])
        writer.writeheader()
        writer.writerows(flatten_metrics(metrics))
    (directory / "logs" / "execution.json").write_text(
        json.dumps(
            {
                "operation": operation,
                "status": manifest["status"],
                "credentials_logged": False,
                "external_commands_executed_from_manifest": False,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (directory / "report.md").write_text(
        "# 실험 실행 기록\n\n실행 상태: "
        + manifest["status"]
        + "\n\n환경·소스·설정은 manifest.json과 environment.json에 기록했습니다. 미측정 항목은 null 또는 미실행 상태입니다.\n",
        encoding="utf-8",
    )
    return {
        "status": manifest["status"],
        "experiment_id": identifier,
        "directory": str(directory),
        "manifest": manifest,
        "metrics": metrics,
    }


async def reproduce_experiment(
    manifest_path, base_directory="artifacts/v4/experiments", allow_changed_source=False
):
    path = Path(manifest_path)
    if path.stat().st_size > 128000:
        raise ValueError("Manifest exceeds size limit")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    validate_config(manifest["operation"], manifest["config"])
    matched = manifest["source_tree_sha256"] == source_snapshot()["source_tree_sha256"]
    if not matched and not allow_changed_source:
        return {"status": "BLOCKED", "reason": "Source tree changed; exact reproduction cannot be claimed"}
    result = await run_experiment(
        manifest["operation"], manifest["config"], base_directory, manifest["experiment_id"]
    )
    result["source_matched"] = matched
    result["environment_matched"] = (
        result["manifest"]["environment_fingerprint"] == manifest["environment_fingerprint"]
    )
    return result
