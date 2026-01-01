"""GDPR compliance models."""

from datetime import datetime, timezone
from enum import Enum as PyEnum

from sqlalchemy import Column, DateTime, Enum, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

from app.db.base import Base, UUIDMixin, TimestampMixin


class ExportStatus(str, PyEnum):
    """Data export request status."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    EXPIRED = "expired"


class DataExportRequest(Base, UUIDMixin, TimestampMixin):
    """GDPR data export request (right to data portability)."""

    __tablename__ = "data_export_requests"

    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    # Status
    status = Column(
        Enum(ExportStatus),
        default=ExportStatus.PENDING,
        nullable=False,
    )

    # Scope
    scope = Column(JSONB, default=dict, nullable=False)  # What data to export

    # Result
    download_url = Column(String(1000), nullable=True)
    download_expires_at = Column(DateTime(timezone=True), nullable=True)

    # Processing
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    error_message = Column(Text, nullable=True)

    # Relationships
    user = relationship("User")


class RetentionPolicy(Base, UUIDMixin, TimestampMixin):
    """Data retention policy configuration."""

    __tablename__ = "retention_policies"

    organization_id = Column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id"),
        nullable=False,
        index=True,
    )

    # Policy configuration
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)

    # What this policy applies to
    object_type = Column(String(100), nullable=False)  # runs, metrics, artifacts, etc.

    # Retention settings
    retention_days = Column(Integer, nullable=False)
    delete_after_retention = Column(String(10), default="true", nullable=False)  # archive or delete

    # Status
    is_active = Column(String(10), default="true", nullable=False)

    # Last execution
    last_run_at = Column(DateTime(timezone=True), nullable=True)
    items_processed = Column(Integer, default=0, nullable=False)
    items_deleted = Column(Integer, default=0, nullable=False)

    # Relationships
    organization = relationship("Organization")

    __table_args__ = (
        Index("ix_retention_policies_org_type", "organization_id", "object_type"),
    )


class DataDeletionRequest(Base, UUIDMixin, TimestampMixin):
    """GDPR data deletion request (right to be forgotten)."""

    __tablename__ = "data_deletion_requests"

    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    # Status
    status = Column(
        Enum(ExportStatus),  # Reuse same status enum
        default=ExportStatus.PENDING,
        nullable=False,
    )

    # Scope - what to delete
    scope = Column(JSONB, default=dict, nullable=False)

    # Verification
    confirmed_at = Column(DateTime(timezone=True), nullable=True)
    confirmation_code = Column(String(100), nullable=True)

    # Processing
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Audit trail
    items_deleted = Column(JSONB, default=dict, nullable=False)
    error_message = Column(Text, nullable=True)

    # Relationships
    user = relationship("User")
