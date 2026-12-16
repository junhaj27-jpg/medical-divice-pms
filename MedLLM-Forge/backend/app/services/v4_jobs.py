import asyncio
import csv
from pathlib import Path
from sqlalchemy import select
from backend.app.models.v4 import (
    ReplayRun,
    ReplayResult,
    MemorySnapshot,
    MemoryIncident,
    CompressionExperiment,
    CompressionResult,
    ContextExperiment,
)


def execute_v4(job, session):
    directory = Path("artifacts/v4/jobs") / job.id
    if job.kind == "traffic_replay":
        from benchmark.replay import generate_workload, run_replay
        from benchmark.replay.report_generator import write_report
        from llm.inference_engine import CustomInferenceEngine, GenerationOptions

        async def run():
            engine = CustomInferenceEngine(
                max_active=min(job.config["concurrency"], 8), max_batch_size=min(job.config["concurrency"], 8)
            )
            await engine.load_model()

            async def rag(request):
                from backend.app.repositories.db import Session
                from backend.app.services.search import search

                def retrieve():
                    with Session() as fresh:
                        return search(fresh, job.owner, request["prompt"], 2)

                hits = await asyncio.to_thread(retrieve)
                if not hits:
                    return {"state": "SKIPPED", "reason": "No owned synthetic evidence found"}
                evidence = " ".join(row["text"] for row in hits)
                # Byte-budgeted context; retrieval is real, Tiny quality is not assumed.
                ids = engine.tokenizer.tokenizer.encode(evidence, bos=False)[:70]
                prompt = "Evidence: " + engine.tokenizer.decode(ids) + " Review."
                return await engine.generate("synthetic-replay", prompt, GenerationOptions(max_new_tokens=4))

            async def tool(request):
                from agents.tools import call_tool

                await asyncio.to_thread(call_tool, "get_model_status", {})
                return {"state": "COMPLETED", "output_tokens": 0}

            try:
                workload = generate_workload(job.config["count"], tuple(job.config["scenarios"]))
                return await run_replay(
                    workload, engine, job.config["concurrency"], job.config["pattern"], rag, tool
                )
            finally:
                await engine.unload_model()

        result = asyncio.run(run())
        write_report(result, directory)
        row = session.scalar(select(ReplayRun).where(ReplayRun.job_id == job.id))
        row.summary = {key: value for key, value in result.items() if key != "results"}
        session.add_all(ReplayResult(run_id=row.id, data=data) for data in result["results"])
    elif job.kind == "memory_analysis":
        from llm.monitoring.memory import run_memory_analysis

        result = asyncio.run(run_memory_analysis(directory, job.config["repeats"], job.config["scenario"]))
        with (directory / "memory_timeline.csv").open(encoding="utf-8") as stream:
            for data in csv.DictReader(stream):
                session.add(MemorySnapshot(owner=job.owner, job_id=job.id, data=data, mode="measured"))
        if result.get("suspected_leak"):
            session.add(
                MemoryIncident(owner=job.owner, job_id=job.id, summary=result, mode="trend_suspicion")
            )
    elif job.kind == "compression":
        from llm.compression.lab import compression_experiment

        result = compression_experiment(directory, job.config["method"], job.config["ratios"])
        experiment = session.scalar(
            select(CompressionExperiment).where(CompressionExperiment.job_id == job.id)
        )
        session.add_all(CompressionResult(experiment_id=experiment.id, data=row) for row in result["results"])
    elif job.kind == "context_evaluation":
        from llm.context.lab import evaluate_context

        result = asyncio.run(
            evaluate_context(
                job.config["lengths"], job.config["methods"], max_chunks=job.config["max_chunks"]
            )
        )
        row = session.scalar(select(ContextExperiment).where(ContextExperiment.job_id == job.id))
        row.result = result
    elif job.kind == "hybrid_inference":
        from llm.hybrid.lab import evaluate_hybrid

        config = {
            **job.config,
            "block_devices": {int(key): value for key, value in job.config["block_devices"].items()},
        }
        result = asyncio.run(evaluate_hybrid(**config))
    elif job.kind == "source_analysis":
        import json
        from backend.app.models.v4 import SourceRepository, SourceSymbol, SourceDependency
        from llm.research.source_analyzer import analyze

        analysis = analyze(job.config["target"], job.config["max_files"], max_bytes=2 * 1024 * 1024)
        if analysis["status"] != "VERIFIED":
            return analysis
        row = SourceRepository(
            owner=job.owner,
            target=analysis["target"],
            revision=analysis["version"],
            manifest={
                key: value for key, value in analysis.items() if key not in {"symbols", "dependencies"}
            },
            mode="static_ast",
        )
        session.add(row)
        session.flush()
        session.add_all(
            SourceSymbol(
                repository_id=row.id,
                file_path=symbol["file"],
                name=symbol["name"],
                line=symbol["line"],
                data=symbol,
            )
            for symbol in analysis["symbols"]
        )
        session.add_all(
            SourceDependency(repository_id=row.id, data=edge) for edge in analysis["dependencies"]
        )
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "source-analysis.json").write_text(json.dumps(analysis, indent=2), encoding="utf-8")
        result = {
            "status": "VERIFIED",
            "repository_id": row.id,
            "symbols": len(analysis["symbols"]),
            "dependencies": len(analysis["dependencies"]),
            "source_executed": False,
        }
    elif job.kind == "fault_lab":
        from llm.fault_tolerance.lab import run_fault_lab

        result = asyncio.run(run_fault_lab(directory))
    elif job.kind in {"experiment", "experiment_reproduce"}:
        from backend.app.models.v4 import ExperimentManifest
        from llm.experiments.runner import run_experiment, reproduce_experiment

        if job.kind == "experiment":
            experiment = asyncio.run(run_experiment(job.config["operation"], job.config["config"]))
        else:
            original = session.get(ExperimentManifest, job.config["experiment_id"])
            if not original or original.owner != job.owner:
                raise ValueError("Experiment not found")
            identifier = original.data["manifest"]["experiment_id"]
            import re

            if not re.fullmatch(r"[a-f0-9]{32}", identifier):
                raise ValueError("Invalid stored experiment ID")
            path = Path("artifacts/v4/experiments") / identifier / "manifest.json"
            experiment = asyncio.run(
                reproduce_experiment(path, allow_changed_source=job.config["allow_changed_source"])
            )
        if "manifest" in experiment:
            record = ExperimentManifest(
                owner=job.owner, job_id=job.id, data=experiment, mode="reproducible_experiment"
            )
            session.add(record)
            session.flush()
            result = {
                "status": experiment["status"],
                "experiment_record_id": record.id,
                "experiment_id": experiment["experiment_id"],
                "manifest": experiment["manifest"],
                "metrics": experiment["metrics"],
            }
        else:
            result = experiment
    elif job.kind == "technical_report":
        import os
        import uuid
        import re
        from backend.app.models.v4 import ExperimentManifest, TechnicalReport
        from llm.reports.generator import generate_report

        experiment = session.get(ExperimentManifest, job.config["experiment_id"])
        if not experiment or experiment.owner != job.owner:
            raise ValueError("Experiment not found")
        identifier = experiment.data["manifest"]["experiment_id"]
        if not re.fullmatch(r"[a-f0-9]{32}", identifier):
            raise ValueError("Invalid stored experiment ID")
        source = Path("artifacts/v4/experiments") / identifier
        try:
            exported = generate_report(
                source,
                job.config["format"],
                source / "reports" / uuid.uuid4().hex,
                font_path=os.getenv("FORGE_REPORT_FONT"),
            )
        except (ImportError, RuntimeError) as exc:
            return {
                "status": "BLOCKED",
                "reason": str(exc)[:200],
                "action": "Install optional report dependencies and a Korean font",
            }
        row = TechnicalReport(
            owner=job.owner,
            experiment_id=experiment.id,
            format=job.config["format"],
            artifact_path=exported["path"],
            manifest=exported,
            mode="measured_data_report",
        )
        session.add(row)
        session.flush()
        result = {
            "status": "VERIFIED",
            "report_id": row.id,
            "download_url": "/api/v1/reports/" + row.id,
            "format": row.format,
            "render_review": exported["render_review"],
        }
    else:
        raise ValueError("Unknown V4 research job")
    session.flush()
    return result
