from sqlalchemy import select
from backend.app.models.advanced import OptimizationJob, OptimizationTrial, ProfilerRun, ProfilerOperator
from llm.optimization.auto_tuner import tune, TuningBudget


def execute_advanced(job, session):
    if job.kind == "optimization":
        row = session.scalar(select(OptimizationJob).where(OptimizationJob.job_id == job.id))
        if row is None:
            row = OptimizationJob(
                owner=job.owner,
                job_id=job.id,
                budget=job.config,
                mode="cpu_fixture" if job.config.get("cpu_fixture") else "gpu",
                status="RUNNING",
            )
            session.add(row)
            session.commit()
        result = tune(TuningBudget(**job.config))
        row.result = result
        row.status = result["status"]
        for item in result.get("trials", []):
            session.add(
                OptimizationTrial(
                    optimization_id=row.id, number=item["number"], config=item["config"], result=item
                )
            )
        session.commit()
        return result
    if job.kind == "profiler":
        from llm.optimization.optimization_runner import run_isolated

        result = run_isolated({"steps": job.config.get("steps", 3)}, [], 60, kind="profiler_cpu")
        row = ProfilerRun(owner=job.owner, job_id=job.id, mode="measured_cpu_operator_fixture", result=result)
        session.add(row)
        session.flush()
        for item in result.get("operators", []):
            session.add(ProfilerOperator(run_id=row.id, name=item["name"], data=item))
        session.commit()
        return result
    raise ValueError("Unknown advanced job")
