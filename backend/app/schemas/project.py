"""Project schemas."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import BaseSchema, TimestampMixin


class ProjectBase(BaseModel):
    """Base project schema."""

    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None


class ProjectCreate(ProjectBase):
    """Project creation schema."""

    slug: str = Field(..., min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")
    is_public: bool = False
    settings: Optional[dict[str, Any]] = None


class ProjectUpdate(BaseModel):
    """Project update schema."""

    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    is_public: Optional[bool] = None
    settings: Optional[dict[str, Any]] = None


class ProjectResponse(BaseSchema, TimestampMixin):
    """Project response schema."""

    id: UUID
    organization_id: UUID
    name: str
    slug: str
    description: Optional[str]
    is_public: bool
    settings: dict[str, Any]
    run_count: int
    artifact_count: int


class ProjectWithRuns(ProjectResponse):
    """Project with recent runs."""

    recent_runs: list["RunSummary"] = []


class RunSummary(BaseSchema):
    """Brief run summary for listings."""

    id: UUID
    run_id: str
    name: Optional[str]
    status: str
    created_at: datetime


ProjectWithRuns.model_rebuild()
