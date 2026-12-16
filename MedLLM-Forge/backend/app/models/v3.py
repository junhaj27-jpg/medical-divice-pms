"""V3 additive tables. Scheduler metadata references the existing jobs queue."""

from sqlalchemy import String, Integer, BigInteger, Float, JSON, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from .entities import Base, Record
from .advanced import Owned


class CustomModelConfig(Owned, Record, Base):
    __tablename__ = "custom_model_configs"
    name: Mapped[str] = mapped_column(String(128))
    config: Mapped[dict] = mapped_column(JSON)


class TransformerExperiment(Owned, Record, Base):
    __tablename__ = "transformer_experiments"
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), unique=True)
    config_id: Mapped[str] = mapped_column(ForeignKey("custom_model_configs.id"))
    result: Mapped[dict] = mapped_column(JSON, default=dict)


class AttentionBenchmark(Owned, Record, Base):
    __tablename__ = "attention_benchmarks"
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), unique=True)
    result: Mapped[dict] = mapped_column(JSON, default=dict)


class GPUReservation(Record, Base):
    __tablename__ = "gpu_reservations"
    resource_key: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    gpu_id: Mapped[str] = mapped_column(String(128), index=True)
    job_id: Mapped[str | None] = mapped_column(ForeignKey("jobs.id"), nullable=True, index=True)
    lease: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    kind: Mapped[str] = mapped_column(String(16))
    total_bytes: Mapped[int] = mapped_column(BigInteger, default=0)
    used_bytes: Mapped[int] = mapped_column(BigInteger, default=0)
    version: Mapped[int] = mapped_column(Integer, default=0)
    expires_at: Mapped[float] = mapped_column(Float, default=0)
    mode: Mapped[str] = mapped_column(String(32), default="simulation")
    state: Mapped[str] = mapped_column(String(32), default="ACTIVE")


class SchedulerJob(Record, Base):
    __tablename__ = "scheduler_jobs"
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), unique=True)
    priority: Mapped[int] = mapped_column(Integer, default=0)
    memory_bytes: Mapped[int] = mapped_column(BigInteger)
    estimated_seconds: Mapped[float] = mapped_column(Float, default=60)
    deadline: Mapped[float | None] = mapped_column(Float, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, default=1)
    worker: Mapped[str | None] = mapped_column(String(128), nullable=True)
    heartbeat: Mapped[float] = mapped_column(Float, default=0)
    lease: Mapped[str | None] = mapped_column(String(64), nullable=True)


class SchedulerEvent(Record, Base):
    __tablename__ = "scheduler_events"
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), index=True)
    event: Mapped[str] = mapped_column(String(64))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)


class BatchingMetric(Owned, Record, Base):
    __tablename__ = "batching_metrics"
    data: Mapped[dict] = mapped_column(JSON)


class KernelBenchmark(Owned, Record, Base):
    __tablename__ = "kernel_benchmarks"
    result: Mapped[dict] = mapped_column(JSON)


class AdapterVersion(Owned, Record, Base):
    __tablename__ = "adapter_versions"
    __table_args__ = (UniqueConstraint("owner", "name", "version"),)
    name: Mapped[str] = mapped_column(String(128))
    version: Mapped[str] = mapped_column(String(64))
    base_model_id: Mapped[str] = mapped_column(ForeignKey("models.id"))
    manifest: Mapped[dict] = mapped_column(JSON)
    active: Mapped[int] = mapped_column(Integer, default=0)


class PromptTemplate(Owned, Record, Base):
    __tablename__ = "prompt_templates"
    name: Mapped[str] = mapped_column(String(128))
    kind: Mapped[str] = mapped_column(String(64))


class PromptVersion(Record, Base):
    __tablename__ = "prompt_versions"
    __table_args__ = (UniqueConstraint("template_id", "version"),)
    template_id: Mapped[str] = mapped_column(ForeignKey("prompt_templates.id"))
    version: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(String(16000))
    variables: Mapped[dict] = mapped_column(JSON)


class GoldenDataset(Owned, Record, Base):
    __tablename__ = "golden_datasets"
    name: Mapped[str] = mapped_column(String(128))
    digest: Mapped[str] = mapped_column(String(64))
    manifest: Mapped[dict] = mapped_column(JSON)


class GoldenTestCase(Record, Base):
    __tablename__ = "golden_test_cases"
    dataset_id: Mapped[str] = mapped_column(ForeignKey("golden_datasets.id"), index=True)
    data: Mapped[dict] = mapped_column(JSON)


class RegressionRun(Owned, Record, Base):
    __tablename__ = "regression_runs"
    dataset_id: Mapped[str] = mapped_column(ForeignKey("golden_datasets.id"))
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), unique=True)
    summary: Mapped[dict] = mapped_column(JSON, default=dict)


class RegressionResult(Record, Base):
    __tablename__ = "regression_results"
    run_id: Mapped[str] = mapped_column(ForeignKey("regression_runs.id"), index=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("golden_test_cases.id"))
    result: Mapped[dict] = mapped_column(JSON)


class DriftBaseline(Owned, Record, Base):
    __tablename__ = "drift_baselines"
    name: Mapped[str] = mapped_column(String(128))
    data: Mapped[dict] = mapped_column(JSON)


class DriftObservation(Owned, Record, Base):
    __tablename__ = "drift_observations"
    baseline_id: Mapped[str] = mapped_column(ForeignKey("drift_baselines.id"))
    result: Mapped[dict] = mapped_column(JSON)


class UserFeedback(Owned, Record, Base):
    __tablename__ = "user_feedback"
    data: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(32), default="PENDING_REVIEW")


class FeedbackReview(Record, Base):
    __tablename__ = "feedback_reviews"
    feedback_id: Mapped[str] = mapped_column(ForeignKey("user_feedback.id"), index=True)
    reviewer: Mapped[str] = mapped_column(String(128))
    decision: Mapped[str] = mapped_column(String(32))
    detail: Mapped[dict] = mapped_column(JSON)


class RetrainingPipeline(Owned, Record, Base):
    __tablename__ = "retraining_pipelines"
    name: Mapped[str] = mapped_column(String(128))
    config: Mapped[dict] = mapped_column(JSON)


class RetrainingExecution(Owned, Record, Base):
    __tablename__ = "retraining_executions"
    pipeline_id: Mapped[str] = mapped_column(ForeignKey("retraining_pipelines.id"))
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), unique=True)
    stages: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(32), default="AWAITING_REVIEW")


class MultimodalDocument(Owned, Record, Base):
    __tablename__ = "multimodal_documents"
    document_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id"), nullable=True)
    manifest: Mapped[dict] = mapped_column(JSON)


class TranscriptionSession(Owned, Record, Base):
    __tablename__ = "transcription_sessions"
    status: Mapped[str] = mapped_column(String(32), default="CREATED")
    consent: Mapped[dict] = mapped_column(JSON)


class ExtractionResult(Owned, Record, Base):
    __tablename__ = "extraction_results"
    document_id: Mapped[str] = mapped_column(ForeignKey("multimodal_documents.id"))
    data: Mapped[dict] = mapped_column(JSON)
