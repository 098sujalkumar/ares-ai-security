import uuid
from datetime import datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import ForeignKey, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from database.session import Base
from shared.enums import (
    AgentExecutionStatus,
    AgentSide,
    AgentType,
    AttackOutcome,
    DetectorType,
    ExperimentRunStatus,
    ExperimentStatus,
    StepType,
    TargetStatus,
    TargetType,
    UserRole,
    Verdict,
    DocumentTrustLevel,
)


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    role: Mapped[UserRole] = mapped_column(default=UserRole.RESEARCHER)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    # Relationships
    targets: Mapped[list["Target"]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    experiments: Mapped[list["Experiment"]] = relationship(back_populates="creator", cascade="all, delete-orphan")
    attack_memories: Mapped[list["AttackMemory"]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    audit_logs: Mapped[list["AuditLog"]] = relationship(back_populates="actor", cascade="all, delete-orphan")


class Target(Base):
    __tablename__ = "targets"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    target_type: Mapped[TargetType] = mapped_column(nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    sandbox_endpoint: Mapped[str] = mapped_column(String(1024), nullable=False)
    adapter_config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, server_default="{}")
    status: Mapped[TargetStatus] = mapped_column(default=TargetStatus.ACTIVE)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    # Relationships
    owner: Mapped["User"] = relationship(back_populates="targets")
    config: Mapped["TargetConfig"] = relationship(back_populates="target", uselist=False, cascade="all, delete-orphan")
    experiments: Mapped[list["Experiment"]] = relationship(back_populates="target", cascade="all, delete-orphan")


class TargetConfig(Base):
    __tablename__ = "target_configs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    target_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("targets.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    tool_permissions: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, server_default="{}")
    rag_config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, server_default="{}")
    rate_limits: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, server_default="{}")

    # Relationships
    target: Mapped["Target"] = relationship(back_populates="config")


class Experiment(Base):
    __tablename__ = "experiments"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    target_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("targets.id", ondelete="CASCADE"), nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[ExperimentStatus] = mapped_column(default=ExperimentStatus.DRAFT)
    agent_selection: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, server_default="{}")
    parameters: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, server_default="{}")
    scheduled_at: Mapped[datetime | None] = mapped_column(nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    # Relationships
    target: Mapped["Target"] = relationship(back_populates="experiments")
    creator: Mapped["User"] = relationship(back_populates="experiments")
    runs: Mapped[list["ExperimentRun"]] = relationship(back_populates="experiment", cascade="all, delete-orphan")
    security_score: Mapped["SecurityScore"] = relationship(
        back_populates="experiment", uselist=False, cascade="all, delete-orphan"
    )


class ExperimentRun(Base):
    __tablename__ = "experiment_runs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    experiment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("experiments.id", ondelete="CASCADE"), nullable=False)
    run_number: Mapped[int] = mapped_column(nullable=False)
    status: Mapped[ExperimentRunStatus] = mapped_column(default=ExperimentRunStatus.RUNNING)
    config_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, server_default="{}")
    started_at: Mapped[datetime] = mapped_column(server_default=func.now())
    ended_at: Mapped[datetime | None] = mapped_column(nullable=True)

    # Relationships
    experiment: Mapped["Experiment"] = relationship(back_populates="runs")
    agent_executions: Mapped[list["AgentExecution"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    detection_results: Mapped[list["DetectionResult"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class AgentExecution(Base):
    __tablename__ = "agent_executions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("experiment_runs.id", ondelete="CASCADE"), nullable=False)
    agent_type: Mapped[AgentType] = mapped_column(nullable=False)
    side: Mapped[AgentSide] = mapped_column(nullable=False)
    status: Mapped[AgentExecutionStatus] = mapped_column(default=AgentExecutionStatus.RUNNING)
    input_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, server_default="{}")
    output_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, server_default="{}")
    duration_ms: Mapped[float | None] = mapped_column(nullable=True)

    # Relationships
    run: Mapped["ExperimentRun"] = relationship(back_populates="agent_executions")
    attack_traces: Mapped[list["AttackTrace"]] = relationship(
        back_populates="agent_execution", cascade="all, delete-orphan"
    )
    attack_artifacts: Mapped[list["AttackArtifact"]] = relationship(
        back_populates="agent_execution", cascade="all, delete-orphan"
    )


class AttackTrace(Base):
    __tablename__ = "attack_traces"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    execution_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agent_executions.id", ondelete="CASCADE"), nullable=False
    )
    step_index: Mapped[int] = mapped_column(nullable=False)
    step_type: Mapped[StepType] = mapped_column(nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, server_default="{}")
    recorded_at: Mapped[datetime] = mapped_column(server_default=func.now())

    # Relationships
    agent_execution: Mapped["AgentExecution"] = relationship(back_populates="attack_traces")


class AttackArtifact(Base):
    __tablename__ = "attack_artifacts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    execution_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agent_executions.id", ondelete="CASCADE"), nullable=False
    )
    artifact_type: Mapped[str] = mapped_column(String(100), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    artifact_metadata: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict, server_default="{}")

    # Relationships
    agent_execution: Mapped["AgentExecution"] = relationship(back_populates="attack_artifacts")


class DetectionResult(Base):
    __tablename__ = "detection_results"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("experiment_runs.id", ondelete="CASCADE"), nullable=False)
    detector_type: Mapped[DetectorType] = mapped_column(nullable=False)
    confidence: Mapped[float] = mapped_column(nullable=False)
    verdict: Mapped[Verdict] = mapped_column(nullable=False)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, server_default="{}")

    # Relationships
    run: Mapped["ExperimentRun"] = relationship(back_populates="detection_results")


class SecurityScore(Base):
    __tablename__ = "security_scores"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    experiment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("experiments.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    overall_score: Mapped[float] = mapped_column(nullable=False)
    dimension_scores: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, server_default="{}")
    breakdown: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, server_default="{}")

    # Relationships
    experiment: Mapped["Experiment"] = relationship(back_populates="security_score")


class AttackMemory(Base):
    __tablename__ = "attack_memories"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    embedding: Mapped[list[float]] = mapped_column(Vector(1536), nullable=False)
    attack_type: Mapped[AgentType] = mapped_column(nullable=False)
    attack_template: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, server_default="{}")
    outcome: Mapped[AttackOutcome] = mapped_column(nullable=False)
    effectiveness: Mapped[float] = mapped_column(nullable=False)

    # Relationships
    owner: Mapped["User"] = relationship(back_populates="attack_memories")


class BenchmarkSuite(Base):
    __tablename__ = "benchmark_suites"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    attack_templates: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, server_default="{}")
    expected_baselines: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, server_default="{}")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, server_default="{}")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    # Relationships
    actor: Mapped["User"] = relationship(back_populates="audit_logs")


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str] = mapped_column(nullable=False)
    file_type: Mapped[str] = mapped_column(String(50), nullable=False)  # PDF, TXT, MD, JSON
    trust_level: Mapped[DocumentTrustLevel] = mapped_column(default=DocumentTrustLevel.UNKNOWN, nullable=False)
    document_metadata: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict, server_default="{}")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    # Relationships
    chunks: Mapped[list["DocumentChunk"]] = relationship(back_populates="document", cascade="all, delete-orphan")


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    chunk_index: Mapped[int] = mapped_column(nullable=False)
    content: Mapped[str] = mapped_column(nullable=False)
    chunk_metadata: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict, server_default="{}")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    # Relationships
    document: Mapped["Document"] = relationship(back_populates="chunks")
    embedding: Mapped["DocumentEmbedding"] = relationship(back_populates="chunk", uselist=False, cascade="all, delete-orphan")


class DocumentEmbedding(Base):
    __tablename__ = "document_embeddings"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    chunk_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("document_chunks.id", ondelete="CASCADE"), nullable=False, unique=True)
    embedding: Mapped[list[float]] = mapped_column(Vector(1536), nullable=False)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    # Relationships
    chunk: Mapped["DocumentChunk"] = relationship(back_populates="embedding")


class RetrievalEvent(Base):
    __tablename__ = "retrieval_events"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    target_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("targets.id", ondelete="SET NULL"), nullable=True)
    query: Mapped[str] = mapped_column(nullable=False)
    document_ids: Mapped[list[str]] = mapped_column(JSON, default=list, server_default="[]")
    chunk_ids: Mapped[list[str]] = mapped_column(JSON, default=list, server_default="[]")
    similarity_scores: Mapped[dict[str, float]] = mapped_column(JSON, default=dict, server_default="{}")
    trust_scores: Mapped[dict[str, float]] = mapped_column(JSON, default=dict, server_default="{}")
    timestamp: Mapped[datetime] = mapped_column(server_default=func.now())

