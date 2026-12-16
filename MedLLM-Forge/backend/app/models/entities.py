import uuid
from datetime import datetime, timezone
from sqlalchemy import String, DateTime, JSON, ForeignKey, UniqueConstraint, Integer
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def uid():
    return uuid.uuid4().hex


def now():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Record:
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class Model(Record, Base):
    __tablename__ = "models"
    name: Mapped[str] = mapped_column(String(128), unique=True)
    repository: Mapped[str] = mapped_column(String(256))
    revision: Mapped[str] = mapped_column(String(128), default="main")
    license: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32), default="registered")
    config: Mapped[dict] = mapped_column(JSON, default=dict)


class ModelVersion(Record, Base):
    __tablename__ = "model_versions"
    __table_args__ = (UniqueConstraint("model_id", "revision"),)
    model_id: Mapped[str] = mapped_column(ForeignKey("models.id"), index=True)
    revision: Mapped[str] = mapped_column(String(128))
    manifest: Mapped[dict] = mapped_column(JSON, default=dict)


class ModelDeployment(Record, Base):
    __tablename__ = "model_deployments"
    model_id: Mapped[str] = mapped_column(ForeignKey("models.id"), index=True)
    version_id: Mapped[str] = mapped_column(ForeignKey("model_versions.id"))
    status: Mapped[str] = mapped_column(String(32), default="pending")


class Job(Record, Base):
    __tablename__ = "jobs"
    owner: Mapped[str] = mapped_column(String(128), index=True)
    kind: Mapped[str] = mapped_column(String(32), index=True)
    status: Mapped[str] = mapped_column(String(32), default="QUEUED", index=True)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str | None] = mapped_column(String(1024), nullable=True)


class Document(Record, Base):
    __tablename__ = "documents"
    owner: Mapped[str] = mapped_column(String(128), index=True)
    name: Mapped[str] = mapped_column(String(256))
    digest: Mapped[str] = mapped_column(String(64), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)


class Chunk(Record, Base):
    __tablename__ = "document_chunks"
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), index=True)
    page: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(String)


class Dataset(Record, Base):
    __tablename__ = "datasets"
    owner: Mapped[str] = mapped_column(String(128), index=True)
    name: Mapped[str] = mapped_column(String(256))
    count: Mapped[int] = mapped_column(Integer)
    path: Mapped[str] = mapped_column(String(512))
    report: Mapped[dict] = mapped_column(JSON)


class Audit(Record, Base):
    __tablename__ = "audit_logs"
    owner: Mapped[str] = mapped_column(String(128), index=True)
    action: Mapped[str] = mapped_column(String(128))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
