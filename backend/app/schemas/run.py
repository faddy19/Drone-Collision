"""Run and metrics schemas."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import BaseSchema, TimestampMixin


class RunBase(BaseModel):
    """Base run schema."""

    name: Optional[str] = None
    config: dict[str, Any] = Field(default_factory=dict)
    tags: list[dict[str, str]] = Field(default_factory=list)
    notes: Optional[str] = None


class RunCreate(RunBase):
    """Run creation schema."""

    run_id: Optional[str] = None  # Auto-generated if not provided
    project_id: UUID


class RunUpdate(BaseModel):
    """Run update schema."""

    name: Optional[str] = None
    notes: Optional[str] = None
    tags: Optional[list[dict[str, str]]] = None
    status: Optional[str] = None


class RunResponse(BaseSchema, TimestampMixin):
    """Run response schema."""

    id: UUID
    project_id: UUID
    run_id: str
    name: Optional[str]
    status: str
    config: dict[str, Any]
    summary: dict[str, Any]
    notes: Optional[str]
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    git_commit: Optional[str]
    git_branch: Optional[str]
    host: Optional[str]
    user_id: Optional[UUID]
    tags: list[dict[str, str]] = []


class RunDetail(RunResponse):
    """Detailed run response with metrics."""

    metrics_keys: list[str] = []
    artifact_count: int = 0


# Ingestion schemas (SDK-facing)
class RunIngest(BaseModel):
    """Run ingestion from SDK."""

    project: str  # org/project format or project slug
    run_id: Optional[str] = None
    name: Optional[str] = None
    config: dict[str, Any] = Field(default_factory=dict)
    tags: list[dict[str, str]] = Field(default_factory=list)
    notes: Optional[str] = None
    git_commit: Optional[str] = None
    git_branch: Optional[str] = None
    git_repo: Optional[str] = None
    host: Optional[str] = None
    username: Optional[str] = None


class RunIngestResponse(BaseModel):
    """Response to run ingestion."""

    run_id: str
    run_uuid: UUID
    project_id: UUID
    status: str = "running"


class MetricIngest(BaseModel):
    """Single metric ingestion."""

    key: str = Field(..., min_length=1, max_length=255)
    value: float
    step: int = 0
    timestamp: Optional[datetime] = None
    epoch: Optional[int] = None


class MetricBatchIngest(BaseModel):
    """Batch metric ingestion."""

    run_id: str
    metrics: list[MetricIngest]


class MetricResponse(BaseSchema):
    """Metric data point response."""

    key: str
    value: float
    step: int
    timestamp: datetime
    epoch: Optional[int]


class MetricSeries(BaseModel):
    """Time series of a metric."""

    key: str
    values: list[float]
    steps: list[int]
    timestamps: list[datetime]


class RunFinish(BaseModel):
    """Run finish request."""

    run_id: str
    status: str = "completed"
    summary: dict[str, Any] = Field(default_factory=dict)


class RunComparison(BaseModel):
    """Run comparison request."""

    run_ids: list[UUID] = Field(..., min_length=2, max_length=10)
    metric_keys: Optional[list[str]] = None
