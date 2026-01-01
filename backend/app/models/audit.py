"""Audit logging and agent run tracking models."""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

from app.db.base import Base, UUIDMixin


class AuditLog(Base, UUIDMixin):
    """Audit log for all significant actions in the system."""

    __tablename__ = "audit_logs"

    # When
    timestamp = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    # Who
    actor_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    actor_type = Column(String(50), default="user", nullable=False)  # user, system, agent

    # What
    action = Column(String(100), nullable=False, index=True)
    object_type = Column(String(100), nullable=False, index=True)
    object_id = Column(String(100), nullable=True)

    # Context
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=True)
    project_id = Column(UUID(as_uuid=True), ForeignKey("projects.id"), nullable=True)

    # Details
    details = Column(JSONB, default=dict, nullable=False)

    # Request context
    ip_address = Column(String(45), nullable=True)  # IPv6 max length
    user_agent = Column(String(500), nullable=True)
    request_id = Column(String(100), nullable=True)

    # Relationships
    actor = relationship("User")
    organization = relationship("Organization")
    project = relationship("Project")

    __table_args__ = (
        Index("ix_audit_logs_org_timestamp", "organization_id", "timestamp"),
        Index("ix_audit_logs_actor_timestamp", "actor_id", "timestamp"),
        Index("ix_audit_logs_object", "object_type", "object_id"),
    )


class AgentRun(Base, UUIDMixin):
    """Record of agent execution for auditability."""

    __tablename__ = "agent_runs"

    # Timing
    started_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    finished_at = Column(DateTime(timezone=True), nullable=True)

    # Agent identification
    agent_name = Column(String(100), nullable=False, index=True)
    agent_version = Column(String(50), nullable=True)

    # Status
    status = Column(String(50), default="running", nullable=False)  # running, completed, failed

    # Input/Output
    input_data = Column(JSONB, default=dict, nullable=False)
    output_data = Column(JSONB, nullable=True)

    # Tool calls made during execution
    tool_calls = Column(JSONB, default=list, nullable=False)

    # Prompts and responses (for auditability)
    prompts = Column(JSONB, default=list, nullable=False)
    responses = Column(JSONB, default=list, nullable=False)

    # Token usage
    input_tokens = Column(Integer, default=0, nullable=False)
    output_tokens = Column(Integer, default=0, nullable=False)

    # Error information
    error_message = Column(Text, nullable=True)
    error_traceback = Column(Text, nullable=True)

    # Context
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=True)
    project_id = Column(UUID(as_uuid=True), ForeignKey("projects.id"), nullable=True)
    triggered_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)

    # Parent run (for sub-agent tracking)
    parent_run_id = Column(UUID(as_uuid=True), ForeignKey("agent_runs.id"), nullable=True)

    # Relationships
    organization = relationship("Organization")
    project = relationship("Project")
    triggered_by = relationship("User")
    parent_run = relationship("AgentRun", remote_side="AgentRun.id")

    __table_args__ = (
        Index("ix_agent_runs_agent_started", "agent_name", "started_at"),
        Index("ix_agent_runs_org_started", "organization_id", "started_at"),
    )
