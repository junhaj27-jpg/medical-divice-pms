import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def run_isolated(config, gpu_ids, timeout_s, kind="vllm", model="Qwen/Qwen2.5-0.5B-Instruct"):
    if kind not in ("vllm", "cpu_fixture", "profiler_cpu"):
        raise ValueError("Unsupported trial kind")
    if not 1 <= timeout_s <= 3600 or any(not isinstance(i, int) or i < 0 for i in gpu_ids):
        raise ValueError("Invalid trial budget")
    with tempfile.TemporaryDirectory(prefix="forge-trial-", dir="artifacts") as folder:
        path = Path(folder) / "trial.json"
        output = Path(folder) / "result.json"
        path.write_text(
            json.dumps({"config": config, "kind": kind, "model": model, "output": str(output)}),
            encoding="utf-8",
        )
        env = {**os.environ, "CUDA_VISIBLE_DEVICES": ",".join(map(str, gpu_ids))}
        process = subprocess.Popen(
            [sys.executable, "-m", "llm.optimization.trial_worker", str(path)],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            process.wait(timeout=timeout_s)
            if output.is_file():
                return json.loads(output.read_text())
            return {"status": "FAILED", "reason": "Trial process failed", "returncode": process.returncode}
        except subprocess.TimeoutExpired:
            return {"status": "FAILED", "reason": "Trial timeout"}
        finally:
            if process.poll() is None:
                process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
