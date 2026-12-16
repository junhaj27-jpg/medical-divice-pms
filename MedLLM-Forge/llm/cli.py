import json
import os
import shutil
from pathlib import Path
import typer
import httpx

app = typer.Typer(no_args_is_help=True, help="MedLLM-Forge V2 local engineering CLI")


def emit(value):
    typer.echo(json.dumps(value, default=str, indent=2, ensure_ascii=False))


def request(method, path, payload=None):
    url = os.getenv("MEDLLM_URL", "http://127.0.0.1:8000")
    key = os.getenv("FORGE_API_KEY", "")
    with httpx.Client(timeout=30) as client:
        response = client.request(
            method, url + path, json=payload, headers={"Authorization": "Bearer " + key}
        )
    if response.is_error:
        typer.echo(response.text, err=True)
        raise typer.Exit(1)
    return response.json()


def file_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


@app.command()
def doctor():
    from llm.optimization.hardware_detector import detect_hardware
    from backend.app.core.config import settings

    result = detect_hardware()
    checks = {}
    for service, url in [("redis", "http://127.0.0.1:6379"), ("qdrant", "http://127.0.0.1:6333/healthz")]:
        if service == "redis":
            try:
                import redis

                redis.Redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1).ping()
                checks[service] = {"status": "VERIFIED"}
            except Exception as exc:
                checks[service] = {
                    "status": "BLOCKED",
                    "reason": type(exc).__name__,
                    "action": "Start configured Redis service",
                }
        else:
            try:
                r = httpx.get(url, timeout=1)
                r.raise_for_status()
                checks[service] = {"status": "VERIFIED"}
            except Exception as exc:
                checks[service] = {
                    "status": "BLOCKED",
                    "reason": type(exc).__name__,
                    "action": "Start Qdrant or configure URL",
                }
    try:
        from backend.app.repositories.db import engine
        from sqlalchemy import text

        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        checks["database"] = {
            "status": "VERIFIED",
            "engine": engine.dialect.name,
            "postgresql_verified": engine.dialect.name == "postgresql",
        }
    except Exception as exc:
        checks["database"] = {"status": "BLOCKED", "reason": type(exc).__name__}
    result["checks"] = checks
    result["model_feasibility"] = {
        "status": "estimated",
        "reason": "Model weights plus cache/workspace must fit; no model loaded by doctor",
        "disk_free_bytes": shutil.disk_usage(".").free,
    }
    emit(result)


def group(name):
    child = typer.Typer(no_args_is_help=True)
    app.add_typer(child, name=name)
    return child


gpu = group("gpu")
model = group("model")
train = group("train")
benchmark = group("benchmark")
optimize = group("optimize")
profile = group("profile")
evaluate = group("evaluate")
deploy = group("deploy")
report = group("report")


@gpu.command("status")
def gpu_status():
    from llm.optimization.hardware_detector import detect_hardware

    emit(detect_hardware())


@model.command("list")
def model_list():
    emit(request("GET", "/api/v1/models"))


@model.command("download")
def model_download(destination: Path, revision: str = typer.Option(..., help="Immutable model commit SHA")):
    if len(revision) != 40 or any(c not in "0123456789abcdef" for c in revision):
        raise typer.BadParameter("Exact 40-character commit SHA required")
    from backend.app.core.config import settings
    from llm.registry.artifacts import download

    emit(download(settings.model_id, revision, destination))


@model.command("serve")
def model_serve(identifier: str):
    emit(request("POST", "/api/v1/models/" + identifier + "/load"))


@model.command("stop")
def model_stop(identifier: str):
    emit(request("POST", "/api/v1/models/" + identifier + "/unload"))


def training_command(method):
    def execute(config: Path):
        from backend.app.schemas.contracts import TrainConfig

        values = file_json(config)
        values["method"] = method
        emit(request("POST", "/api/v1/training/jobs", TrainConfig(**values).model_dump()))

    return execute


for method in ["sft", "lora", "qlora", "dpo", "grpo"]:
    train.command(method)(training_command(method))


@benchmark.command("run")
def benchmark_run(config: Path):
    emit(request("POST", "/api/v1/benchmark/run", file_json(config)))


@benchmark.command("compare")
def benchmark_compare(left: Path, right: Path):
    a, b = file_json(left), file_json(right)
    fields = ["mean_s", "p95_s", "requests_per_second", "tokens_per_second"]
    emit(
        {
            k: {
                "left": a.get(k),
                "right": b.get(k),
                "ratio": b[k] / a[k]
                if isinstance(a.get(k), (int, float)) and a[k] and isinstance(b.get(k), (int, float))
                else None,
            }
            for k in fields
        }
    )


@optimize.command("run")
def optimization_run(max_trials: int = 3, timeout: int = 60, cpu_fixture: bool = False):
    from llm.optimization.auto_tuner import tune, TuningBudget

    emit(tune(TuningBudget(max_trials=max_trials, timeout_s=timeout, cpu_fixture=cpu_fixture)))


@profile.command("run")
def profile_run(steps: int = 3):
    from llm.benchmark.profiler import profile_cpu

    emit(profile_cpu(steps))


@evaluate.command("run")
def evaluation_run(config: Path):
    emit(request("POST", "/api/v1/evaluation/run", file_json(config)))


@deploy.command("validate")
def deployment_validate(identifier: str, config: Path):
    emit(request("POST", "/api/v2/deployments/" + identifier + "/validate", file_json(config)))


@report.command("generate")
def report_generate(source: Path, output: Path, format: str = "markdown"):
    if output.exists():
        raise typer.BadParameter("Output must be a new path")
    data = file_json(source)
    if format == "json":
        content = json.dumps(data, indent=2, ensure_ascii=False)
    elif format == "markdown":
        content = (
            "# Experiment report\n\n```json\n" + json.dumps(data, indent=2, ensure_ascii=False) + "\n```\n"
        )
    else:
        raise typer.BadParameter("Supported formats: json, markdown")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")
    emit({"output": str(output), "status": "VERIFIED", "format": format})


transformer = typer.Typer(help="Local educational Transformer; no model download")
attention_lab = typer.Typer(help="Equivalent-weight attention measurements")
scheduler_cli = typer.Typer(help="Existing jobs queue resource metadata")
app.add_typer(transformer, name="transformer")
app.add_typer(attention_lab, name="attention")
app.add_typer(scheduler_cli, name="scheduler")


@transformer.command("inspect")
def transformer_inspect(preset: str = "tiny"):
    import torch
    from llm.custom_model import ModelConfig, MiniTransformer

    with torch.device("meta"):
        model = MiniTransformer(ModelConfig.preset(preset))
    emit(model.inspect())


@transformer.command("train")
def transformer_train(corpus: Path, output: Path, steps: int = 20, resume: Path = None):
    from llm.custom_model.trainer import train_tiny

    if output.exists():
        raise typer.BadParameter("Output must be a new checkpoint path")
    emit(train_tiny(corpus.read_text(encoding="utf-8").splitlines(), output, steps=steps, resume=resume))


@transformer.command("generate")
def transformer_generate(checkpoint: Path, prompt: str, max_tokens: int = 32):
    import torch
    from llm.custom_model.checkpoint import load_checkpoint
    from llm.custom_model import ByteTokenizer
    from llm.custom_model.generation import generate

    model, state = load_checkpoint(checkpoint)
    tokenizer = ByteTokenizer()
    ids = list(generate(model.eval(), torch.tensor([tokenizer.encode(prompt)]), max_new_tokens=max_tokens))
    emit(
        {
            "text": tokenizer.decode(ids),
            "token_ids": ids,
            "training_steps": state["step"],
            "pretrained": False,
            "purpose": "educational; not validated medical advice",
        }
    )


@attention_lab.command("benchmark")
def attention_benchmark(output: Path, lengths: str = "128,256", repeats: int = 3, device: str = "cpu"):
    from llm.custom_model.attention_lab import benchmark_attention

    if output.exists():
        raise typer.BadParameter("Output must be a new path")
    result = benchmark_attention(tuple(int(n) for n in lengths.split(",")), repeats, device)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    emit({"output": str(output), "status": result["status"], "rows": len(result["results"])})


@scheduler_cli.command("status")
def scheduler_status():
    emit(request("GET", "/api/v3/scheduler/status"))


@scheduler_cli.command("jobs")
def scheduler_jobs():
    emit(request("GET", "/api/v3/scheduler/jobs"))


kernel_cli = group("kernel")
prompt_cli = group("prompt")
drift_cli = group("drift")
feedback_cli = group("feedback")
regression_cli = group("regression")
retrain_cli = group("retrain")
multimodal_cli = group("multimodal")
audio_cli = group("audio")
system_cli = group("system")
portfolio_cli = group("portfolio")


@model.command("inspect")
@model.command("parameters")
def model_parameters(preset: str = "tiny"):
    transformer_inspect(preset)


@kernel_cli.command("benchmark")
def kernel_run(repeats: int = 10):
    from kernels.benchmark import benchmark

    emit(benchmark(repeats))


@prompt_cli.command("compare")
def prompt_compare(config: Path):
    from llm.quality.prompts import compare
    from llm.custom_model import ByteTokenizer

    data = file_json(config)
    emit(
        compare(
            data["left"],
            data["right"],
            data["values"],
            data["declared"],
            ByteTokenizer().encode,
            data.get("price_per_million"),
        )
    )


@drift_cli.command("analyze")
def drift_analyze(config: Path):
    from llm.quality.drift import analyze

    data = file_json(config)
    emit(analyze(data["baseline"], data["observed"], data.get("minimum_samples", 30)))


@feedback_cli.command("export")
def feedback_export():
    emit(request("GET", "/api/v3/feedback/export"))


@regression_cli.command("run")
def regression_run(config: Path):
    emit(request("POST", "/api/v3/regression/run", file_json(config)))


@retrain_cli.command("start")
def retrain_start(config: Path, output: Path):
    from llm.training.retraining import run_pipeline

    data = file_json(config)
    emit(
        run_pipeline(
            data["rows"], data["golden_cases"], output, data.get("steps", 10), data.get("baseline_p95")
        )
    )


@multimodal_cli.command("extract")
def multimodal_extract(source: Path, rights_confirmed: bool = False):
    from multimodal.document import extract
    from multimodal.extraction import review_document

    result = extract(source, rights_confirmed)
    emit({"extraction": result.model_dump(), "review": review_document(result)})


@audio_cli.command("transcribe")
def audio_transcribe(source: Path, model_directory: Path):
    import wave
    import numpy as np
    from multimodal.audio import transcribe

    with wave.open(str(source), "rb") as audio:
        if audio.getnchannels() != 1 or audio.getframerate() != 16000 or audio.getsampwidth() != 2:
            raise typer.BadParameter("16 kHz mono PCM16 WAV required")
        if audio.getnframes() > 16000 * 120:
            raise typer.BadParameter("Maximum audio duration is 120 seconds")
        samples = np.frombuffer(audio.readframes(audio.getnframes()), dtype="<i2").astype(np.float32) / 32768
    emit(transcribe(samples, model_directory))


@system_cli.command("diagnose")
def system_diagnose():
    doctor()


@portfolio_cli.command("report")
def portfolio_report(source: Path, output: Path):
    report_generate(source, output, "markdown")


engine_cli = group("engine")
tokens_cli = group("tokens")


@app.command("audit")
def project_audit():
    from scripts.project_audit import audit

    result = audit()
    emit(
        {
            "files": result["files"],
            "symbols": result["symbols"],
            "parse_errors": result["parse_errors"],
            "report": "artifacts/v4/project-audit.json",
        }
    )


@engine_cli.command("start")
def engine_start(training_job_id: str = None, seed: int = 7):
    emit(request("POST", "/api/v1/engine/load", {"training_job_id": training_job_id, "seed": seed}))


@engine_cli.command("generate")
@tokens_cli.command("visualize")
def engine_generate(prompt: str, max_tokens: int = 16, temperature: float = 0):
    emit(
        request(
            "POST",
            "/api/v1/engine/generate",
            {"prompt": prompt, "max_new_tokens": max_tokens, "temperature": temperature},
        )
    )


@engine_cli.command("benchmark")
def engine_benchmark(output: Path, repeats: int = 5, concurrency: int = 2):
    import asyncio
    from llm.inference_engine.benchmark import benchmark

    if output.exists():
        raise typer.BadParameter("Use a new result path")
    result = asyncio.run(benchmark(repeats, concurrency))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    emit({"output": str(output), "p95_s": result["p95_s"], "status": result["status"]})


replay_cli = group("replay")
memory_cli = group("memory")
cache_cli = group("cache")
compress_cli = group("compress")
context_cli = group("context")
rag_cli = group("rag")
source_cli = group("source")
experiment_cli = group("experiment")


@replay_cli.command("generate")
def replay_generate(output: Path, count: int = 6, scenarios: str = "A,B,C,D,E,F"):
    from benchmark.replay import generate_workload

    if output.exists():
        raise typer.BadParameter("Use a new workload file")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(generate_workload(count, tuple(scenarios.split(","))), indent=2), encoding="utf-8"
    )
    emit({"output": str(output), "source": "synthetic"})


@replay_cli.command("run")
def replay_run(workload: Path, output: Path, concurrency: int = 1, pattern: str = "constant"):
    import asyncio
    from llm.inference_engine import CustomInferenceEngine
    from benchmark.replay import run_replay
    from benchmark.replay.report_generator import write_report

    async def run():
        engine = CustomInferenceEngine()
        await engine.load_model()
        try:
            return await run_replay(file_json(workload), engine, concurrency, pattern)
        finally:
            await engine.unload_model()

    if output.exists() and any(output.iterdir()):
        raise typer.BadParameter("Use a new empty result directory")
    result = asyncio.run(run())
    write_report(result, output)
    emit(result["summary"] | {"status": result["status"], "output": str(output)})


@replay_cli.command("report")
def replay_report(source: Path, output: Path):
    from benchmark.replay.report_generator import write_report

    emit({"output": write_report(file_json(source), output)})


@memory_cli.command("analyze")
def memory_analyze(output: Path, repeats: int = 10, scenario: str = "load_unload"):
    import asyncio
    from llm.monitoring.memory import run_memory_analysis

    emit(asyncio.run(run_memory_analysis(output, repeats, scenario)))


@cache_cli.command("stats")
def cache_stats():
    emit(request("GET", "/api/v1/cache/statistics"))


@cache_cli.command("invalidate")
def cache_invalidate(namespace_hash: str = None):
    emit(request("POST", "/api/v1/cache/invalidate", {"namespace_hash": namespace_hash}))


@compress_cli.command("run")
def compress_run(output: Path, method: str = "magnitude"):
    from llm.compression.lab import compression_experiment

    emit(compression_experiment(output, method))


@compress_cli.command("compare")
def compress_compare(left: Path, right: Path):
    a, b = file_json(left), file_json(right)
    emit(
        {
            "left": a.get("results"),
            "right": b.get("results"),
            "scope": "measured table only; compare same model/data/settings before claiming speedup",
        }
    )


@context_cli.command("benchmark")
def context_benchmark(output: Path, lengths: str = "512", methods: str = "full,rag"):
    import asyncio
    from llm.context.lab import evaluate_context

    if output.exists():
        raise typer.BadParameter("Use a new output path")
    result = asyncio.run(evaluate_context([int(value) for value in lengths.split(",")], methods.split(",")))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    emit({"output": str(output), "status": result["status"]})


@rag_cli.command("diagnose")
def rag_diagnose(config: Path):
    emit(request("POST", "/api/v1/rag/diagnose", file_json(config)))


@source_cli.command("analyze")
def source_analyze(output: Path, target: str = "mini_transformer", max_files: int = 50):
    from llm.research.source_analyzer import analyze

    if output.exists():
        raise typer.BadParameter("Use a new output path")
    result = analyze(target, max_files)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    emit({"output": str(output), "status": result["status"]})


@source_cli.command("graph")
def source_graph(source: Path):
    from llm.research.source_analyzer import mermaid

    typer.echo(mermaid(file_json(source)))


@experiment_cli.command("list")
def experiment_list():
    emit(request("GET", "/api/v1/experiments"))


@experiment_cli.command("compare")
def experiment_compare(left: str, right: str):
    from urllib.parse import urlencode

    emit(request("GET", "/api/v1/experiments/compare?" + urlencode({"left": left, "right": right})))


@experiment_cli.command("run")
def experiment_run(config: Path, output: Path):
    import asyncio
    from llm.experiments.runner import run_experiment

    value = file_json(config)
    emit(asyncio.run(run_experiment(value["operation"], value["config"], output)))


@experiment_cli.command("reproduce")
def experiment_reproduce(
    manifest: Path, output: Path = Path("artifacts/v4/experiments"), allow_changed_source: bool = False
):
    import asyncio
    from llm.experiments.runner import reproduce_experiment

    emit(asyncio.run(reproduce_experiment(manifest, output, allow_changed_source)))


@regression_cli.command("check")
def performance_regression(left: Path, right: Path):
    from llm.benchmark.regression import check_regression

    result = check_regression(file_json(left), file_json(right))
    emit(result)
    if result["status"] == "FAILED":
        raise typer.Exit(1)
    if result["status"] == "INCONCLUSIVE":
        raise typer.Exit(2)


@report.command("technical")
@report.command("portfolio")
def technical_report(experiment: Path, output: Path, format: str = "markdown"):
    from llm.reports.generator import generate_report

    emit(generate_report(experiment, format, output))


def install_cli_errors(target):
    from functools import wraps

    def guarded(callback):
        @wraps(callback)
        def run(*args, **kwargs):
            try:
                return callback(*args, **kwargs)
            except (ValueError, OSError, RuntimeError, httpx.HTTPError) as exc:
                typer.echo(
                    f"Error: {exc}. Check command --help, input limits and optional dependencies.", err=True
                )
                raise typer.Exit(2) from None

        return run

    for command in target.registered_commands:
        if command.callback:
            command.callback = guarded(command.callback)
    for child in target.registered_groups:
        install_cli_errors(child.typer_instance)


install_cli_errors(app)


if __name__ == "__main__":
    app()
