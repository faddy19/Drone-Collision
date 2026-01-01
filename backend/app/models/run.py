"""Run and Metrics models."""

from datetime import datetime, timezone
from enum import Enum as PyEnum

from sqlalchemy import (
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

from app.db.base import Base, TimestampMixin, UUIDMixin, SoftDeleteMixin


class RunStatus(str, PyEnum):
    """Run status enumeration."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CRASHED = "crashed"
    KILLED = "killed"


class Run(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """Experiment run model."""

    __tablename__ = "runs"

    project_id = Column(
        UUID(as_uuid=True),
        ForeignKey("projects.id"),
        nullable=False,
        index=True,
    )

    # Run identification
    name = Column(String(255), nullable=True)  # Optional friendly name
    run_id = Column(String(100), nullable=False, index=True)  # User-provided or generated

    # Status
    status = Column(
        Enum(RunStatus),
        default=RunStatus.PENDING,
        nullable=False,
        index=True,
    )

    # Timing
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    heartbeat_at = Column(DateTime(timezone=True), nullable=True)

    # Configuration
    config = Column(JSONB, default=dict, nullable=False)

    # Summary metrics (denormalized for quick access)
    summary = Column(JSONB, default=dict, nullable=False)

    # Notes and description
    notes = Column(Text, nullable=True)

    # Git info (optional)
    git_commit = Column(String(40), nullable=True)
    git_branch = Column(String(255), nullable=True)
    git_repo = Column(String(500), nullable=True)
    git_dirty = Column(String(10), nullable=True)  # "true" or "false"

    # Host info
    host = Column(String(255), nullable=True)
    username = Column(String(255), nullable=True)

    # Created by
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)

    # Relationships
    project = relationship("Project", back_populates="runs")
    metrics = relationship("Metric", back_populates="run", cascade="all, delete-orphan")
    tags = relationship("RunTag", back_populates="run", cascade="all, delete-orphan")
    user = relationship("User")

    __table_args__ = (
        Index("ix_runs_project_status", "project_id", "status"),
        Index("ix_runs_project_created", "project_id", "created_at"),
    )


class Metric(Base):
    """Time-series metric data point."""

    __tablename__ = "metrics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(
        UUID(as_uuid=True),
        ForeignKey("runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Metric identification
    key = Column(String(255), nullable=False, index=True)

    # Value and step
    value = Column(Float, nullable=False)
    step = Column(Integer, nullable=False, default=0)

    # Timestamp
    timestamp = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Optional epoch for training loops
    epoch = Column(Integer, nullable=True)

    # Relationships
    run = relationship("Run", back_populates="metrics")

    __table_args__ = (
        Index("ix_metrics_run_key", "run_id", "key"),
        Index("ix_metrics_run_key_step", "run_id", "key", "step"),
    )


class RunTag(Base, UUIDMixin):
    """Tags associated with runs."""

    __tablename__ = "run_tags"

    run_id = Column(
        UUID(as_uuid=True),
        ForeignKey("runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    key = Column(String(255), nullable=False)
    value = Column(String(500), nullable=True)

    # Relationships
    run = relationship("Run", back_populates="tags")

    __table_args__ = (
        Index("ix_run_tags_run_key", "run_id", "key"),
    )
