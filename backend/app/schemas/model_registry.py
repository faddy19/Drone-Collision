"""Model registry schemas."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import BaseSchema, TimestampMixin


class ModelBase(BaseModel):
    """Base model schema."""

    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)


class ModelCreate(ModelBase):
    """Model creation schema."""

    project_id: UUID


class ModelUpdate(BaseModel):
    """Model update schema."""

    description: Optional[str] = None
    metadata: Optional[dict[str, Any]] = None
    tags: Optional[list[str]] = None


class ModelResponse(BaseSchema, TimestampMixin):
    """Model response schema."""

    id: UUID
    project_id: UUID
    name: str
    description: Optional[str]
    metadata: dict[str, Any]
    tags: list[str]


class ModelWithVersions(ModelResponse):
    """Model with version list."""

    versions: list["ModelVersionResponse"] = []
    staging_version: Optional["ModelVersionResponse"] = None
    production_version: Optional["ModelVersionResponse"] = None


# Version schemas
class ModelVersionCreate(BaseModel):
    """Model version creation."""

    model_id: UUID
    version: str = Field(..., min_length=1, max_length=50)
    artifact_version_id: UUID
    description: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    source_run_id: Optional[UUID] = None


class ModelVersionUpdate(BaseModel):
    """Model version update."""

    description: Optional[str] = None
    metadata: Optional[dict[str, Any]] = None


class ModelVersionResponse(BaseSchema, TimestampMixin):
    """Model version response."""

    id: UUID
    model_id: UUID
    version: str
    artifact_version_id: UUID
    stage: str
    description: Optional[str]
    metadata: dict[str, Any]
    source_run_id: Optional[UUID]
    created_by_id: Optional[UUID]


class ModelVersionDetail(ModelVersionResponse):
    """Detailed model version."""

    model_name: str
    artifact_version: Optional[dict[str, Any]] = None
    approvals: list["ApprovalResponse"] = []


# Stage transition
class StageTransitionRequest(BaseModel):
    """Request to transition model version stage."""

    new_stage: str = Field(..., pattern=r"^(none|staging|production|archived)$")
    comment: Optional[str] = None


class StageTransitionResponse(BaseModel):
    """Stage transition response."""

    model_version_id: UUID
    old_stage: str
    new_stage: str
    requires_approval: bool
    approval_id: Optional[UUID] = None


# Approval schemas
class ApprovalRequest(BaseModel):
    """Request approval for stage transition."""

    model_version_id: UUID
    requested_stage: str = Field(..., pattern=r"^(staging|production)$")
    comment: Optional[str] = None


class ApprovalDecision(BaseModel):
    """Approve or reject a request."""

    status: str = Field(..., pattern=r"^(approved|rejected)$")
    comment: Optional[str] = None


class ApprovalResponse(BaseSchema):
    """Approval response."""

    id: UUID
    model_version_id: UUID
    status: str
    requested_stage: str
    comment: Optional[str]
    requested_by_id: UUID
    reviewed_by_id: Optional[UUID]
    reviewed_at: Optional[datetime]
    created_at: datetime


ModelWithVersions.model_rebuild()
ModelVersionDetail.model_rebuild()
