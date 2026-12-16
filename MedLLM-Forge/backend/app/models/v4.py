from sqlalchemy import String, JSON, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column
from .entities import Base, Record
from .advanced import Owned


class InferenceEngine(Owned, Record, Base):
    __tablename__ = "inference_engines"
    backend: Mapped[str] = mapped_column(String(32))
    model_revision: Mapped[str] = mapped_column(String(512))
    config: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(32), default="LOADED")


class EngineRequestRecord(Owned, Record, Base):
    __tablename__ = "engine_requests"
    engine_id: Mapped[str] = mapped_column(ForeignKey("inference_engines.id"), index=True)
    state: Mapped[str] = mapped_column(String(32), index=True)
    config: Mapped[dict] = mapped_column(JSON)
    summary: Mapped[dict] = mapped_column(JSON, default=dict)
    sensitive: Mapped[int] = mapped_column(Integer, default=0)


class EngineMetric(Owned, Record, Base):
    __tablename__ = "engine_metrics"
    engine_id: Mapped[str] = mapped_column(ForeignKey("inference_engines.id"), index=True)
    data: Mapped[dict] = mapped_column(JSON)


class TokenEvent(Record, Base):
    __tablename__ = "token_events"
    request_id: Mapped[str] = mapped_column(ForeignKey("engine_requests.id"), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    data: Mapped[dict] = mapped_column(JSON)


class ReplayWorkload(Owned, Record, Base):
    __tablename__ = "replay_workloads"
    name: Mapped[str] = mapped_column(String(128))
    config: Mapped[dict] = mapped_column(JSON)


class ReplayRun(Owned, Record, Base):
    __tablename__ = "replay_runs"
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), unique=True)
    workload_id: Mapped[str] = mapped_column(ForeignKey("replay_workloads.id"))
    summary: Mapped[dict] = mapped_column(JSON, default=dict)


class ReplayResult(Record, Base):
    __tablename__ = "replay_results"
    run_id: Mapped[str] = mapped_column(ForeignKey("replay_runs.id"), index=True)
    data: Mapped[dict] = mapped_column(JSON)


class MemorySnapshot(Owned, Record, Base):
    __tablename__ = "memory_snapshots"
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), index=True)
    data: Mapped[dict] = mapped_column(JSON)


class MemoryIncident(Owned, Record, Base):
    __tablename__ = "memory_incidents"
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), index=True)
    summary: Mapped[dict] = mapped_column(JSON)


class CacheEntry(Owned, Record, Base):
    __tablename__ = "cache_entries"
    namespace_hash: Mapped[str] = mapped_column(String(64), index=True)
    key_hash: Mapped[str] = mapped_column(String(64), index=True)
    metadata_json: Mapped[dict] = mapped_column(JSON)


class CacheStatistic(Owned, Record, Base):
    __tablename__ = "cache_statistics"
    namespace_hash: Mapped[str] = mapped_column(String(64), index=True)
    data: Mapped[dict] = mapped_column(JSON)


class CompressionExperiment(Owned, Record, Base):
    __tablename__ = "compression_experiments"
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), unique=True)
    config: Mapped[dict] = mapped_column(JSON)


class CompressionResult(Record, Base):
    __tablename__ = "compression_results"
    experiment_id: Mapped[str] = mapped_column(ForeignKey("compression_experiments.id"), index=True)
    data: Mapped[dict] = mapped_column(JSON)


class ContextExperiment(Owned, Record, Base):
    __tablename__ = "context_experiments"
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), unique=True)
    config: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict] = mapped_column(JSON, default=dict)


class RAGDiagnostic(Owned, Record, Base):
    __tablename__ = "rag_diagnostics"
    request_id: Mapped[str] = mapped_column(String(64), index=True)
    data: Mapped[dict] = mapped_column(JSON)


class SourceRepository(Owned, Record, Base):
    __tablename__ = "source_repositories"
    target: Mapped[str] = mapped_column(String(128))
    revision: Mapped[str] = mapped_column(String(128))
    manifest: Mapped[dict] = mapped_column(JSON)


class SourceSymbol(Record, Base):
    __tablename__ = "source_symbols"
    repository_id: Mapped[str] = mapped_column(ForeignKey("source_repositories.id"), index=True)
    file_path: Mapped[str] = mapped_column(String(1000))
    name: Mapped[str] = mapped_column(String(256))
    line: Mapped[int] = mapped_column(Integer)
    data: Mapped[dict] = mapped_column(JSON)


class SourceDependency(Record, Base):
    __tablename__ = "source_dependencies"
    repository_id: Mapped[str] = mapped_column(ForeignKey("source_repositories.id"), index=True)
    data: Mapped[dict] = mapped_column(JSON)


class PerformanceBaseline(Owned, Record, Base):
    __tablename__ = "performance_baselines"
    name: Mapped[str] = mapped_column(String(128))
    conditions: Mapped[dict] = mapped_column(JSON)
    metrics: Mapped[dict] = mapped_column(JSON)


class RegressionCheck(Owned, Record, Base):
    __tablename__ = "regression_checks"
    baseline_id: Mapped[str] = mapped_column(ForeignKey("performance_baselines.id"), index=True)
    data: Mapped[dict] = mapped_column(JSON)


class ExperimentManifest(Owned, Record, Base):
    __tablename__ = "experiment_manifests"
    research_id: Mapped[str | None] = mapped_column(ForeignKey("research_experiments.id"), nullable=True)
    job_id: Mapped[str | None] = mapped_column(ForeignKey("jobs.id"), nullable=True, index=True)
    data: Mapped[dict] = mapped_column(JSON)


class TechnicalReport(Owned, Record, Base):
    __tablename__ = "technical_reports"
    experiment_id: Mapped[str] = mapped_column(ForeignKey("experiment_manifests.id"), index=True)
    format: Mapped[str] = mapped_column(String(16))
    artifact_path: Mapped[str] = mapped_column(String(1000))
    manifest: Mapped[dict] = mapped_column(JSON)
