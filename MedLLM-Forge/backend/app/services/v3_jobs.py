from pathlib import Path
from sqlalchemy import select
from backend.app.models.v3 import TransformerExperiment, AttentionBenchmark


def execute_v3(job, session):
    if job.kind == "transformer_train":
        from llm.custom_model.trainer import train_tiny

        output = Path("artifacts/custom_model") / job.id / "checkpoint.pt"
        result = train_tiny(job.config["texts"], output, steps=job.config.get("steps", 20))
        from backend.app.models.entities import Model, ModelVersion
        from llm.custom_model.checkpoint import load_checkpoint
        from llm.serving.multi_lora import fingerprint
        model, _ = load_checkpoint(output)
        base = Model(name="Mini Transformer " + job.id, repository="custom:mini-transformer",
                     revision=job.id, license="caller-supplied corpus; rights review required", status="trained",
                     config={"owner": job.owner, "job_id": job.id, "pretrained": False})
        session.add(base)
        session.flush()
        result["registry_model_id"] = base.id
        result["base_fingerprint"] = fingerprint(model)
        session.add(ModelVersion(model_id=base.id, revision=job.id,
                                 manifest={"checkpoint": str(output), "sha256_weights": result["base_fingerprint"],
                                           "training_steps": job.config.get("steps", 20), "pretrained": False}))
        row = session.scalar(select(TransformerExperiment).where(TransformerExperiment.job_id == job.id))
    elif job.kind == "attention_benchmark":
        from llm.custom_model.attention_lab import benchmark_attention

        result = benchmark_attention(job.config.get("lengths", [128, 256]), job.config.get("repeats", 3))
        row = session.scalar(select(AttentionBenchmark).where(AttentionBenchmark.job_id == job.id))
    elif job.kind == "regression":
        import asyncio
        import json
        from backend.app.models.v3 import GoldenTestCase, RegressionRun, RegressionResult
        from backend.app.schemas.contracts import Generation, Message
        from llm.serving.engine import engine
        from llm.evaluation.regression import run_regression

        row = session.scalar(select(RegressionRun).where(RegressionRun.job_id == job.id))
        if not engine.loaded_id:
            row.summary = {"status": "BLOCKED", "reason": "Load model in the executing worker first"}
            return row.summary
        records = session.scalars(
            select(GoldenTestCase).where(GoldenTestCase.dataset_id == row.dataset_id)
        ).all()

        async def one(prompt):
            request = Generation(
                model=engine.loaded_id,
                messages=[Message(role="user", content=prompt)],
                temperature=0,
                max_tokens=job.config.get("max_tokens", 128),
            )
            text = ""
            async for frame in engine.stream(request):
                if frame != "[DONE]":
                    text += json.loads(frame)["choices"][0].get("delta", {}).get("content", "")
            return text

        result = run_regression(
            [r.data for r in records], lambda prompt: asyncio.run(one(prompt)), job.config.get("baseline_p95")
        )
        result["model_id"] = engine.loaded_id
        row.summary = {key: value for key, value in result.items() if key != "results"}
        for record, scored in zip(records, result["results"]):
            session.add(RegressionResult(run_id=row.id, case_id=record.id, result=scored))
        session.flush()
        return result
    else:
        raise ValueError("Unknown V3 executor")
    row.result = result
    session.flush()
    return result
