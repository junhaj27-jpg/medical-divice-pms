from sqlalchemy import String, ForeignKey, JSON, Float, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from backend.app.models.entities import Base, Record


class Owned:
    owner: Mapped[str] = mapped_column(String(128), index=True)
    mode: Mapped[str] = mapped_column(String(40), default="user_input")


class HardwareProfile(Owned, Record, Base):
    __tablename__ = "hardware_profiles"
    data: Mapped[dict] = mapped_column(JSON)


class OptimizationJob(Owned, Record, Base):
    __tablename__ = "optimization_jobs"
    job_id: Mapped[str | None] = mapped_column(ForeignKey("jobs.id"), nullable=True, index=True)
    budget: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(32), default="QUEUED")
    result: Mapped[dict] = mapped_column(JSON, default=dict)


class OptimizationTrial(Record, Base):
    __tablename__ = "optimization_trials"
    __table_args__ = (UniqueConstraint("optimization_id", "number"),)
    optimization_id: Mapped[str] = mapped_column(ForeignKey("optimization_jobs.id"), index=True)
    number: Mapped[int] = mapped_column(Integer)
    config: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict] = mapped_column(JSON)


class ServingSnapshot(Owned, Record, Base):
    __tablename__ = "serving_snapshots"
    data: Mapped[dict] = mapped_column(JSON)


class KVCacheMetric(Owned, Record, Base):
    __tablename__ = "kv_cache_metrics"
    configuration: Mapped[dict] = mapped_column(JSON)
    data: Mapped[dict] = mapped_column(JSON)


class RoutingPolicy(Owned, Record, Base):
    __tablename__ = "routing_policies"
    name: Mapped[str] = mapped_column(String(128))
    policy: Mapped[dict] = mapped_column(JSON)


class RoutingDecision(Owned, Record, Base):
    __tablename__ = "routing_decisions"
    policy_id: Mapped[str | None] = mapped_column(ForeignKey("routing_policies.id"), nullable=True)
    result: Mapped[dict] = mapped_column(JSON)


class DistillationJob(Owned, Record, Base):
    __tablename__ = "distillation_jobs"
    job_id: Mapped[str | None] = mapped_column(ForeignKey("jobs.id"), nullable=True)
    teacher_id: Mapped[str | None] = mapped_column(ForeignKey("models.id"), nullable=True)
    student_id: Mapped[str | None] = mapped_column(ForeignKey("models.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="DRAFT")
    config: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict] = mapped_column(JSON, default=dict)


class PreferenceDataset(Owned, Record, Base):
    __tablename__ = "preference_datasets"
    dataset_id: Mapped[str | None] = mapped_column(ForeignKey("datasets.id"), nullable=True)
    data: Mapped[dict] = mapped_column(JSON)


class RewardMetric(Owned, Record, Base):
    __tablename__ = "reward_metrics"
    job_id: Mapped[str | None] = mapped_column(ForeignKey("jobs.id"), nullable=True, index=True)
    step: Mapped[int] = mapped_column(Integer, default=0)
    data: Mapped[dict] = mapped_column(JSON)


class DistributedWorker(Owned, Record, Base):
    __tablename__ = "distributed_workers"
    hostname: Mapped[str] = mapped_column(String(128))
    rank: Mapped[int] = mapped_column(Integer)
    gpu_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    heartbeat_s: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(32))


class ProfilerRun(Owned, Record, Base):
    __tablename__ = "profiler_runs"
    job_id: Mapped[str | None] = mapped_column(ForeignKey("jobs.id"), nullable=True)
    result: Mapped[dict] = mapped_column(JSON)


class ProfilerOperator(Record, Base):
    __tablename__ = "profiler_operators"
    run_id: Mapped[str] = mapped_column(ForeignKey("profiler_runs.id"), index=True)
    name: Mapped[str] = mapped_column(String(256))
    data: Mapped[dict] = mapped_column(JSON)


class DeploymentStrategy(Owned, Record, Base):
    __tablename__ = "deployment_strategies"
    model_id: Mapped[str] = mapped_column(ForeignKey("models.id"), index=True)
    previous_version_id: Mapped[str | None] = mapped_column(ForeignKey("model_versions.id"), nullable=True)
    candidate_version_id: Mapped[str] = mapped_column(ForeignKey("model_versions.id"))
    strategy: Mapped[str] = mapped_column(String(32))
    state: Mapped[str] = mapped_column(String(32), default="DRAFT")
    limits: Mapped[dict] = mapped_column(JSON)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)
    generation: Mapped[int] = mapped_column(Integer, default=0)


class DeploymentEvent(Record, Base):
    __tablename__ = "deployment_events"
    strategy_id: Mapped[str] = mapped_column(ForeignKey("deployment_strategies.id"), index=True)
    event: Mapped[str] = mapped_column(String(64))
    detail: Mapped[dict] = mapped_column(JSON)


class RequestTrace(Owned, Record, Base):
    __tablename__ = "request_traces"
    trace_id: Mapped[str] = mapped_column(String(32), index=True)
    span_id: Mapped[str] = mapped_column(String(16))
    parent_span_id: Mapped[str | None] = mapped_column(String(16), nullable=True)
    stage: Mapped[str] = mapped_column(String(128))
    duration_ms: Mapped[float] = mapped_column(Float)
    attributes: Mapped[dict] = mapped_column(JSON, default=dict)


class InferenceCost(Owned, Record, Base):
    __tablename__ = "inference_costs"
    trace_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    inputs: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict] = mapped_column(JSON)


class SystemIncident(Owned, Record, Base):
    __tablename__ = "system_incidents"
    incident_type: Mapped[str] = mapped_column(String(64), index=True)
    severity: Mapped[str] = mapped_column(String(16))
    summary: Mapped[str] = mapped_column(String(512))


class IncidentAnalysis(Record, Base):
    __tablename__ = "incident_analysis"
    incident_id: Mapped[str] = mapped_column(ForeignKey("system_incidents.id"), index=True)
    data: Mapped[dict] = mapped_column(JSON)


class ResearchExperiment(Owned, Record, Base):
    __tablename__ = "research_experiments"
    name: Mapped[str] = mapped_column(String(256))
    hypothesis: Mapped[str] = mapped_column(String(4000))
    configuration: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    limitations: Mapped[str] = mapped_column(String(4000), default="")
    command: Mapped[str] = mapped_column(String(2000))
    status: Mapped[str] = mapped_column(String(32), default="REGISTERED")
