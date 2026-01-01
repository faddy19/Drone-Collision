"""Model registry models."""

from datetime import datetime, timezone
from enum import Enum as PyEnum

from sqlalchemy import (
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
    Boolean,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

from app.db.base import Base, TimestampMixin, UUIDMixin, SoftDeleteMixin


class ModelStage(str, PyEnum):
    """Model stage in the registry lifecycle."""
    NONE = "none"
    STAGING = "staging"
    PRODUCTION = "production"
    ARCHIVED = "archived"


class ApprovalStatus(str, PyEnum):
    """Approval status for model versions."""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class Model(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """Registered model in the model registry."""

    __tablename__ = "models"

    project_id = Column(
        UUID(as_uuid=True),
        ForeignKey("projects.id"),
        nullable=False,
        index=True,
    )

    # Model identification
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)

    # Metadata
    metadata = Column(JSONB, default=dict, nullable=False)

    # Tags for categorization
    tags = Column(JSONB, default=list, nullable=False)

    # Relationships
    project = relationship("Project", back_populates="models")
    versions = relationship(
        "ModelVersion",
        back_populates="model",
        cascade="all, delete-orphan",
        order_by="ModelVersion.version.desc()",
    )

    __table_args__ = (
        Index("ix_models_project_name", "project_id", "name", unique=True),
    )


class ModelVersion(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """Version of a registered model."""

    __tablename__ = "model_versions"

    model_id = Column(
        UUID(as_uuid=True),
        ForeignKey("models.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Version number
    version = Column(String(50), nullable=False)  # Semantic version or integer

    # Link to artifact version containing the model files
    artifact_version_id = Column(
        UUID(as_uuid=True),
        ForeignKey("artifact_versions.id"),
        nullable=False,
    )

    # Stage
    stage = Column(
        Enum(ModelStage),
        default=ModelStage.NONE,
        nullable=False,
        index=True,
    )

    # Description for this version
    description = Column(Text, nullable=True)

    # Metadata (hyperparams, metrics, etc.)
    metadata = Column(JSONB, default=dict, nullable=False)

    # Training run that produced this model
    source_run_id = Column(UUID(as_uuid=True), ForeignKey("runs.id"), nullable=True)

    # Creator
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)

    # Relationships
    model = relationship("Model", back_populates="versions")
    artifact_version = relationship("ArtifactVersion")
    source_run = relationship("Run")
    created_by = relationship("User")
    approvals = relationship(
        "ModelApproval",
        back_populates="model_version",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_model_versions_model_version", "model_id", "version", unique=True),
        Index("ix_model_versions_stage", "model_id", "stage"),
    )


class ModelApproval(Base, UUIDMixin, TimestampMixin):
    """Approval record for model version promotion."""

    __tablename__ = "model_approvals"

    model_version_id = Column(
        UUID(as_uuid=True),
        ForeignKey("model_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Approval details
    status = Column(
        Enum(ApprovalStatus),
        default=ApprovalStatus.PENDING,
        nullable=False,
    )
    requested_stage = Column(Enum(ModelStage), nullable=False)
    comment = Column(Text, nullable=True)

    # Requester and approver
    requested_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    reviewed_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    model_version = relationship("ModelVersion", back_populates="approvals")
    requested_by = relationship("User", foreign_keys=[requested_by_id])
    reviewed_by = relationship("User", foreign_keys=[reviewed_by_id])
