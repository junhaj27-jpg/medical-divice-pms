"""Launch only the repository's validated trainer, without arbitrary shell/code input."""

import json
import os
from pathlib import Path
import subprocess
import sys
import uuid
from llm.training.distributed import DistributedPlan, validate_plan
from llm.optimization.hardware_detector import detect_hardware
from backend.app.schemas.contracts import TrainConfig


def launch(plan: DistributedPlan, config: TrainConfig, dataset_path, timeout_s=3600):
    validation = validate_plan(plan, detect_hardware())
    if not validation["valid"]:
        return validation
    if sys.platform != "linux":
        return {"status": "SKIPPED", "reason": "Distributed execution profile requires Linux/CUDA"}
    if plan.strategy in ("tensor_parallel", "pipeline_parallel", "ray"):
        return {
            "status": "SKIPPED",
            "reason": "TP/PP use isolated vLLM experiments; Ray cluster execution adapter not implemented",
        }
    if not 1 <= timeout_s <= 86400:
        raise ValueError("Invalid timeout")
    dataset = Path(dataset_path).resolve()
    if not dataset.is_file() or not dataset.is_relative_to(Path("artifacts/datasets").resolve()):
        raise ValueError("Use a validated uploaded dataset")
    target = Path("artifacts/distributed") / uuid.uuid4().hex
    target.mkdir(parents=True)
    spec = target / "job.json"
    spec.write_text(
        json.dumps(
            {
                "training": config.model_dump(),
                "strategy": plan.strategy,
                "dataset": str(dataset),
                "job_id": target.name,
            }
        ),
        encoding="utf-8",
    )
    if plan.strategy == "accelerate":
        command = [
            sys.executable,
            "-m",
            "accelerate.commands.launch",
            "--multi_gpu",
            "--num_processes",
            str(plan.world_size),
            "--num_machines",
            "1",
            "-m",
            "llm.training.distributed_worker",
            str(spec),
        ]
    else:
        command = [
            sys.executable,
            "-m",
            "torch.distributed.run",
            "--standalone",
            "--nproc-per-node",
            str(plan.world_size),
            "-m",
            "llm.training.distributed_worker",
            str(spec),
        ]
    env = {**os.environ, "CUDA_VISIBLE_DEVICES": ",".join(map(str, plan.gpu_ids)), "HF_HUB_OFFLINE": "1"}
    with (target / "workers.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen(command, env=env, stdout=log, stderr=log, start_new_session=True)
        try:
            code = process.wait(timeout=timeout_s)
            return {
                "status": "VERIFIED" if code == 0 else "FAILED",
                "world_size": plan.world_size,
                "strategy": plan.strategy,
                "log": str(target / "workers.log"),
                "actual_speedup": None,
                "limitations": "No speedup claim without paired single-GPU baseline",
            }
        except subprocess.TimeoutExpired:
            return {"status": "FAILED", "reason": "Distributed timeout"}
        finally:
            if process.poll() is None:
                import signal

                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
