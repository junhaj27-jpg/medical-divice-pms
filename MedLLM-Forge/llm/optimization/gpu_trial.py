"""Linux-only isolated vLLM experiment. No remote endpoint, shell or downloads."""

import json
import os
import secrets
import signal
import socket
import subprocess
import sys
import time


def run_gpu_trial(spec):
    if sys.platform != "linux":
        return {"status": "SKIPPED", "reason": "Isolated vLLM executor requires Linux"}
    from llm.optimization.config_optimizer import ServingConfig, cli_args, supported_flags
    from backend.app.core.config import settings
    from huggingface_hub import snapshot_download
    from llm.benchmark.runner import percentile
    import httpx

    config = ServingConfig(**spec["config"])
    if spec["model"] != settings.model_id:
        raise ValueError("Only configured allowlisted model can be evaluated")
    local = snapshot_download(spec["model"], local_files_only=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    key = secrets.token_hex(32)
    command = [
        sys.executable,
        "-m",
        "vllm.entrypoints.openai.api_server",
        "--model",
        local,
        "--served-model-name",
        spec["model"],
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--api-key",
        key,
        *cli_args(config, supported_flags()["flags"]),
    ]
    environment = {**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}
    server = subprocess.Popen(
        command, env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True
    )

    def interrupted(signum, frame):
        raise SystemExit(128 + signum)

    old_handler = signal.signal(signal.SIGTERM, interrupted)
    base = f"http://127.0.0.1:{port}"
    headers = {"Authorization": "Bearer " + key}
    try:
        with httpx.Client(timeout=10) as client:
            deadline = time.monotonic() + 180
            while time.monotonic() < deadline:
                if server.poll() is not None:
                    raise RuntimeError("vLLM process exited during startup; check artifact/capability")
                try:
                    if client.get(base + "/health", headers=headers).status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(0.25)
            else:
                raise TimeoutError("vLLM readiness timeout")
            payload = {
                "model": spec["model"],
                "messages": [{"role": "user", "content": "Reply with the word CAPA only."}],
                "temperature": 0,
                "max_tokens": 16,
                "stream": True,
                "stream_options": {"include_usage": True},
            }
            samples = []
            errors = 0
            for iteration in range(4):
                start = time.perf_counter()
                first = None
                text = ""
                tokens = None
                try:
                    with client.stream(
                        "POST", base + "/v1/chat/completions", headers=headers, json=payload, timeout=60
                    ) as response:
                        response.raise_for_status()
                        for line in response.iter_lines():
                            if not line.startswith("data: ") or line[6:] == "[DONE]":
                                continue
                            event = json.loads(line[6:])
                            if event.get("usage"):
                                tokens = event["usage"]["completion_tokens"]
                            for choice in event.get("choices", []):
                                content = choice.get("delta", {}).get("content", "")
                                if content:
                                    if first is None:
                                        first = time.perf_counter() - start
                                    text += content
                    sample = {
                        "latency_s": time.perf_counter() - start,
                        "ttft_s": first,
                        "tokens": tokens,
                        "quality_pass": text.strip().strip(".").casefold() == "capa",
                    }
                    if iteration:
                        samples.append(sample)
                except httpx.HTTPError:
                    if iteration:
                        errors += 1
            if not samples or any(s["ttft_s"] is None or s["tokens"] is None for s in samples):
                raise RuntimeError("Incomplete real streaming/usage measurements")
            # Device snapshot, explicitly not peak or per-model VRAM.
            import pynvml as nv

            nv.nvmlInit()
            physical = [int(i) for i in os.environ["CUDA_VISIBLE_DEVICES"].split(",")]
            memory = sum(nv.nvmlDeviceGetMemoryInfo(nv.nvmlDeviceGetHandleByIndex(i)).used for i in physical)
            return {
                "status": "VERIFIED",
                "mode": "measured_vllm_gpu",
                "throughput": sum(s["tokens"] for s in samples) / sum(s["latency_s"] for s in samples),
                "ttft_s": sum(s["ttft_s"] for s in samples) / len(samples),
                "p95_s": percentile([s["latency_s"] for s in samples], 95),
                "memory_bytes": memory,
                "memory_source": "selected-device NVML snapshot; includes other processes, not peak",
                "error_rate": errors / 3,
                "quality_pass": all(s["quality_pass"] for s in samples),
                "samples": samples,
                "warmup_excluded": True,
                "limitations": "Fixed CAPA exact-output gate is a smoke gate, not medical quality evaluation",
            }
    finally:
        signal.signal(signal.SIGTERM, old_handler)
        if server.poll() is None:
            os.killpg(server.pid, signal.SIGTERM)
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(server.pid, signal.SIGKILL)
                server.wait()
