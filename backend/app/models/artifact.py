"""Artifact and versioning models."""

from enum import Enum as PyEnum

from sqlalchemy import (
    Column,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    BigInteger,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

from app.db.base import Base, TimestampMixin, UUIDMixin, SoftDeleteMixin


class ArtifactType(str, PyEnum):
    """Artifact type enumeration."""
    DATASET = "dataset"
    MODEL = "model"
    CODE = "code"
    FILE = "file"
    TABLE = "table"
    IMAGE = "image"
    OTHER = "other"


class Artifact(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """Artifact model - named collection of files with versions."""

    __tablename__ = "artifacts"

    project_id = Column(
        UUID(as_uuid=True),
        ForeignKey("projects.id"),
        nullable=False,
        index=True,
    )

    # Artifact identification
    name = Column(String(255), nullable=False)
    type = Column(String(50), default=ArtifactType.OTHER.value, nullable=False)
    description = Column(Text, nullable=True)

    # Metadata
    metadata = Column(JSONB, default=dict, nullable=False)

    # Latest version tracking (denormalized)
    latest_version = Column(Integer, default=0, nullable=False)

    # Relationships
    project = relationship("Project", back_populates="artifacts")
    versions = relationship(
        "ArtifactVersion",
        back_populates="artifact",
        cascade="all, delete-orphan",
        order_by="ArtifactVersion.version.desc()",
    )

    __table_args__ = (
        Index("ix_artifacts_project_name", "project_id", "name", unique=True),
        Index("ix_artifacts_project_type", "project_id", "type"),
    )


class ArtifactVersion(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """Artifact version - immutable snapshot of an artifact."""

    __tablename__ = "artifact_versions"

    artifact_id = Column(
        UUID(as_uuid=True),
        ForeignKey("artifacts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Version number
    version = Column(Integer, nullable=False)

    # Content hash for deduplication
    digest = Column(String(64), nullable=False, index=True)  # SHA-256

    # Storage location
    storage_uri = Column(String(1000), nullable=False)
    storage_backend = Column(String(50), default="minio", nullable=False)

    # Size in bytes
    size_bytes = Column(BigInteger, default=0, nullable=False)

    # File manifest
    manifest = Column(JSONB, default=dict, nullable=False)

    # Metadata for this version
    metadata = Column(JSONB, default=dict, nullable=False)

    # Lineage - what created this artifact
    source_run_id = Column(UUID(as_uuid=True), ForeignKey("runs.id"), nullable=True)
    source_artifact_ids = Column(JSONB, default=list, nullable=False)  # List of parent artifact version IDs

    # Aliases (e.g., "latest", "production")
    aliases = Column(JSONB, default=list, nullable=False)

    # Who created this version
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)

    # Relationships
    artifact = relationship("Artifact", back_populates="versions")
    source_run = relationship("Run")
    created_by = relationship("User")

    __table_args__ = (
        Index("ix_artifact_versions_artifact_version", "artifact_id", "version", unique=True),
    )
