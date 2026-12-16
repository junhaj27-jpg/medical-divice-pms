import json
import csv
import io
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select, update
from backend.app.security.auth import identity, admin
from backend.app.repositories.db import db
from backend.app.models.entities import Model, ModelVersion
from backend.app.models.advanced import (
    HardwareProfile,
    OptimizationJob,
    OptimizationTrial,
    KVCacheMetric,
    RoutingDecision,
    ServingSnapshot,
    RewardMetric,
    DistributedWorker,
    DeploymentStrategy,
    DeploymentEvent,
    InferenceCost,
    SystemIncident,
    IncidentAnalysis,
    ResearchExperiment,
    RequestTrace,
)
from backend.app.schemas.advanced import (
    KVRequest,
    RouteInput,
    LogInput,
    RewardInput,
    ExperimentInput,
    DeploymentInput,
    DeploymentCheck,
    TransitionInput,
)
from backend.app.services.costs import CostInput, calculate_cost
from backend.app.services.costs import summarize_costs
from backend.app.services.incidents import analyze_logs
from llm.optimization.hardware_detector import detect_hardware
from llm.optimization.memory_estimator import ModelShape
from llm.optimization.kv_simulator import simulate
from llm.optimization.recommendation import recommend
from llm.optimization.auto_tuner import TuningBudget
from llm.serving.router import route, Candidate
from llm.serving.inspector import collect
from llm.serving.deployment import validate_deployment, next_state, DeploymentLimits
from llm.training.reward_breakdown import breakdown
from llm.training.distributed import DistributedPlan, validate_plan, worker_health
from llm.training.distillation import filter_teacher_responses
from backend.app.models.advanced import ProfilerRun, ProfilerOperator

router = APIRouter(prefix="/api/v2", tags=["V2"])


@router.get("/costs/summary")
def cost_summary(observed_days: int = 1, user=Depends(identity), s=Depends(db)):
    from datetime import datetime, timezone, timedelta

    if not 1 <= observed_days <= 366:
        raise HTTPException(422, "Observed days must be 1..366")
    start = datetime.now(timezone.utc) - timedelta(days=observed_days)
    rows = s.scalars(
        select(InferenceCost).where(InferenceCost.owner == user["sub"], InferenceCost.created_at >= start)
    ).all()
    return summarize_costs(rows, observed_days)


@router.put("/models/{id}/routing-profile")
def routing_profile(id: str, payload: Candidate, user=Depends(identity), s=Depends(db)):
    admin(user)
    model = s.get(Model, id)
    if not model:
        raise HTTPException(404, "Model not found")
    if payload.model_id != id:
        raise HTTPException(422, "Routing profile model ID mismatch")
    model.config = {
        **model.config,
        "routing": payload.model_dump(exclude={"model_id", "ready"}),
        "routing_provenance": "operator_submitted_not_independently_measured",
    }
    s.commit()
    return {
        "model_id": id,
        "provenance": model.config["routing_provenance"],
        "profile": model.config["routing"],
    }


@router.get("/profiler/runs")
def profiler_runs(user=Depends(identity), s=Depends(db)):
    return [record(r) for r in s.scalars(select(ProfilerRun).where(ProfilerRun.owner == user["sub"]))]


@router.get("/profiler/runs/{id}/operators")
def profiler_operators(id: str, user=Depends(identity), s=Depends(db)):
    owned(s, ProfilerRun, id, user)
    return [record(r) for r in s.scalars(select(ProfilerOperator).where(ProfilerOperator.run_id == id))]


@router.get("/profiler/runs/{id}/trace")
def profiler_trace(id: str, user=Depends(identity), s=Depends(db)):
    from pathlib import Path
    from fastapi.responses import FileResponse

    row = owned(s, ProfilerRun, id, user)
    value = row.result.get("trace_path")
    if not value:
        raise HTTPException(404, "Trace is unavailable")
    path = Path(value).resolve()
    if not path.is_relative_to(Path("artifacts/profiler").resolve()) or not path.is_file():
        raise HTTPException(404, "Trace is unavailable")
    return FileResponse(path, media_type="application/json", filename="profiler-" + id + ".json")


@router.get("/models/{id}/versions")
def versions(id: str, user=Depends(identity), s=Depends(db)):
    if not s.get(Model, id):
        raise HTTPException(404, "Model not found")
    return [record(r) for r in s.scalars(select(ModelVersion).where(ModelVersion.model_id == id))]


def save(s, row):
    s.add(row)
    s.commit()
    return row


def record(row):
    return {c.name: getattr(row, c.name) for c in row.__table__.columns}


def owned(s, model, id, user):
    row = s.get(model, id)
    if row is None or row.owner != user["sub"]:
        raise HTTPException(404, "Record not found")
    return row


def queue(s, user, kind, config):
    from backend.app.services.job_queue import submit_job

    return submit_job(s, user, kind, config)


@router.get("/hardware")
def hardware(user=Depends(identity), s=Depends(db)):
    result = detect_hardware()
    save(s, HardwareProfile(owner=user["sub"], mode="measured", data=result))
    return result


@router.post("/optimization/recommend")
def recommendation(shape: ModelShape, user=Depends(identity)):
    return recommend(shape, detect_hardware())


@router.post("/optimization/jobs", status_code=202)
def optimization(payload: TuningBudget, user=Depends(identity), s=Depends(db)):
    admin(user)
    return queue(s, user, "optimization", payload.model_dump())


@router.get("/optimization/jobs")
def optimization_jobs(user=Depends(identity), s=Depends(db)):
    return [record(r) for r in s.scalars(select(OptimizationJob).where(OptimizationJob.owner == user["sub"]))]


@router.get("/optimization/jobs/{id}/trials")
def optimization_trials(id: str, user=Depends(identity), s=Depends(db)):
    owned(s, OptimizationJob, id, user)
    return [
        record(r) for r in s.scalars(select(OptimizationTrial).where(OptimizationTrial.optimization_id == id))
    ]


@router.post("/kv/simulate")
def kv(payload: KVRequest, user=Depends(identity), s=Depends(db)):
    try:
        result = simulate(
            payload.shape, payload.lengths, payload.block_size, payload.capacity_blocks, payload.precision
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    save(
        s,
        KVCacheMetric(owner=user["sub"], mode="simulation", configuration=payload.model_dump(), data=result),
    )
    return result


@router.get("/serving/inspector")
async def inspector(user=Depends(identity), s=Depends(db)):
    try:
        result = await collect()
    except Exception as exc:
        raise HTTPException(503, "Serving inspector unavailable: " + type(exc).__name__) from None
    save(
        s,
        ServingSnapshot(
            owner=user["sub"],
            mode="measured" if result["status"] == "VERIFIED" else "unsupported",
            data=result,
        ),
    )
    return result


@router.post("/router/decide")
def decide(payload: RouteInput, user=Depends(identity), s=Depends(db)):
    candidates = []
    for m in s.scalars(select(Model)):
        data = m.config.get("routing", {})
        candidates.append(
            Candidate(
                model_id=m.id,
                ready=m.status == "loaded",
                **{
                    k: v
                    for k, v in data.items()
                    if k in Candidate.model_fields and k not in {"model_id", "ready"}
                },
            )
        )
    try:
        result = route(candidates, payload.request, user["sub"], payload.failed_ids)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    save(s, RoutingDecision(owner=user["sub"], mode="policy_decision", result=result))
    return result


@router.post("/distillation/filter")
def distillation_filter(rows: list[dict], user=Depends(identity)):
    admin(user)
    if len(rows) > 1000:
        raise HTTPException(422, "Maximum 1000 teacher rows")
    return filter_teacher_responses(rows)


@router.post("/reinforcement/reward")
def reward(payload: RewardInput, user=Depends(identity), s=Depends(db)):
    result = breakdown(
        payload.text, payload.expected, payload.evidence, payload.expected_tools, payload.actual_tools
    )
    save(s, RewardMetric(owner=user["sub"], mode="ground_truth_evaluation", data=result))
    return result


@router.post("/distributed/validate")
def distributed(payload: DistributedPlan, user=Depends(identity)):
    admin(user)
    return validate_plan(payload, detect_hardware())


@router.get("/distributed/workers")
def workers(user=Depends(identity), s=Depends(db)):
    result = []
    for row in s.scalars(select(DistributedWorker).where(DistributedWorker.owner == user["sub"])):
        value = record(row)
        value["health"] = worker_health(row.heartbeat_s)
        result.append(value)
    return result


@router.post("/profiler/jobs", status_code=202)
def profiler(user=Depends(identity), s=Depends(db)):
    admin(user)
    return queue(s, user, "profiler", {"steps": 3})


@router.post("/costs")
def costs(payload: CostInput, user=Depends(identity), s=Depends(db)):
    result = calculate_cost(payload)
    row = save(
        s,
        InferenceCost(
            owner=user["sub"], mode="estimated", inputs=payload.model_dump(mode="json"), result=result
        ),
    )
    return {"id": row.id, **result}


@router.get("/costs")
def cost_history(user=Depends(identity), s=Depends(db)):
    return [record(r) for r in s.scalars(select(InferenceCost).where(InferenceCost.owner == user["sub"]))]


@router.post("/incidents/analyze")
def incidents(payload: LogInput, user=Depends(identity), s=Depends(db)):
    result = analyze_logs(payload.text)
    for finding in result["findings"]:
        row = SystemIncident(
            owner=user["sub"],
            mode="pattern_analysis",
            incident_type=finding["incident_type"],
            severity=finding["severity"],
            summary=finding["summary"],
        )
        s.add(row)
        s.flush()
        s.add(IncidentAnalysis(incident_id=row.id, data=finding))
    s.commit()
    return result


@router.get("/traces")
def traces(user=Depends(identity), s=Depends(db)):
    rows = s.scalars(
        select(RequestTrace)
        .where(RequestTrace.owner == user["sub"])
        .order_by(RequestTrace.created_at.desc())
        .limit(500)
    )
    return [record(r) for r in rows]


@router.get("/traces/{trace_id}")
def trace_detail(trace_id: str, user=Depends(identity), s=Depends(db)):
    rows = s.scalars(
        select(RequestTrace).where(RequestTrace.owner == user["sub"], RequestTrace.trace_id == trace_id)
    ).all()
    if not rows:
        raise HTTPException(404, "Trace not found")
    return [record(r) for r in rows]


@router.post("/deployments", status_code=201)
def deployment(payload: DeploymentInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    candidate = s.get(ModelVersion, payload.candidate_version_id)
    old = s.get(ModelVersion, payload.previous_version_id) if payload.previous_version_id else None
    if (
        not candidate
        or candidate.model_id != payload.model_id
        or (payload.previous_version_id and (not old or old.model_id != payload.model_id))
    ):
        raise HTTPException(422, "Versions must belong to the registered model")
    row = DeploymentStrategy(
        owner=user["sub"],
        mode="validation_only",
        **payload.model_dump(exclude={"limits"}),
        limits=payload.limits.model_dump(),
    )
    save(s, row)
    return record(row)


@router.get("/deployments")
def deployments(user=Depends(identity), s=Depends(db)):
    return [
        record(r)
        for r in s.scalars(select(DeploymentStrategy).where(DeploymentStrategy.owner == user["sub"]))
    ]


@router.post("/deployments/{id}/validate")
def deploy_validate(id: str, payload: DeploymentCheck, user=Depends(identity), s=Depends(db)):
    admin(user)
    row = owned(s, DeploymentStrategy, id, user)
    if row.state != "DRAFT":
        raise HTTPException(409, "Already validated")
    result = validate_deployment(
        DeploymentLimits(**row.limits),
        payload.measurements,
        payload.available_bytes,
        payload.old_bytes,
        payload.new_bytes,
    )
    row.evidence = {
        "inputs": payload.model_dump(),
        "result": result,
        "provenance": "user_submitted_not_independently_measured",
    }
    if result["valid"]:
        row.state = next_state(row.state, "validate")
        row.generation += 1
    s.add(DeploymentEvent(strategy_id=row.id, event="validate", detail=result))
    s.commit()
    return record(row)


@router.post("/deployments/{id}/transition")
def deploy_transition(id: str, payload: TransitionInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    row = owned(s, DeploymentStrategy, id, user)
    if payload.execute_production:
        raise HTTPException(501, "Production execution not implemented; separate explicit approval required")
    if row.generation != payload.expected_generation:
        raise HTTPException(409, "Stale deployment generation")
    try:
        new_state = next_state(row.state, payload.event)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None
    changed = s.execute(
        update(DeploymentStrategy)
        .where(DeploymentStrategy.id == id, DeploymentStrategy.generation == payload.expected_generation)
        .values(state=new_state, generation=payload.expected_generation + 1)
    )
    if changed.rowcount != 1:
        s.rollback()
        raise HTTPException(409, "Concurrent transition conflict")
    s.add(
        DeploymentEvent(
            strategy_id=id,
            event=payload.event,
            detail={"mode": "validation_only", "production_traffic_changed": False},
        )
    )
    s.commit()
    s.refresh(row)
    return record(row)


@router.post("/research/experiments", status_code=201)
def experiment(payload: ExperimentInput, user=Depends(identity), s=Depends(db)):
    admin(user)
    row = ResearchExperiment(owner=user["sub"], **payload.model_dump())
    save(s, row)
    return record(row)


@router.get("/research/experiments")
def experiments(user=Depends(identity), s=Depends(db)):
    return [
        record(r)
        for r in s.scalars(select(ResearchExperiment).where(ResearchExperiment.owner == user["sub"]))
    ]


@router.get("/research/experiments/{id}/export")
def export_experiment(id: str, format: str = "json", user=Depends(identity), s=Depends(db)):
    row = owned(s, ResearchExperiment, id, user)
    data = record(row)
    if format == "json":
        return Response(json.dumps(data, default=str, ensure_ascii=False), media_type="application/json")
    if format == "markdown":
        return Response(
            "# "
            + row.name
            + "\n\n"
            + row.hypothesis
            + "\n\n```json\n"
            + json.dumps(row.result, indent=2, ensure_ascii=False)
            + "\n```\n\n재현 명령어(자동 실행하지 않음): `"
            + row.command
            + "`\n\n"
            + row.limitations,
            media_type="text/markdown",
        )
    if format == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["field", "value"])
        for key, value in data.items():
            value = (
                json.dumps(value, default=str, ensure_ascii=False) if isinstance(value, dict) else str(value)
            )
            # CSV formula injection prevention for spreadsheet viewers.
            if value.startswith(("=", "+", "-", "@")):
                value = "'" + value
            writer.writerow([key, value])
        return Response(output.getvalue(), media_type="text/csv")
    raise HTTPException(422, "Supported: json, markdown, csv; PDF export is not implemented")
