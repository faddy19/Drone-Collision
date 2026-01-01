"""Artifact schemas."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import BaseSchema, TimestampMixin


class ArtifactBase(BaseModel):
    """Base artifact schema."""

    name: str = Field(..., min_length=1, max_length=255)
    type: str = Field(default="other")
    description: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ArtifactCreate(ArtifactBase):
    """Artifact creation schema."""

    project_id: UUID


class ArtifactUpdate(BaseModel):
    """Artifact update schema."""

    description: Optional[str] = None
    metadata: Optional[dict[str, Any]] = None


class ArtifactResponse(BaseSchema, TimestampMixin):
    """Artifact response schema."""

    id: UUID
    project_id: UUID
    name: str
    type: str
    description: Optional[str]
    metadata: dict[str, Any]
    latest_version: int


class ArtifactWithVersions(ArtifactResponse):
    """Artifact with version list."""

    versions: list["ArtifactVersionResponse"] = []


# Version schemas
class ArtifactVersionCreate(BaseModel):
    """Artifact version creation."""

    artifact_id: UUID
    digest: str = Field(..., min_length=64, max_length=64)
    storage_uri: str
    size_bytes: int = 0
    manifest: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    source_run_id: Optional[UUID] = None
    source_artifact_ids: list[UUID] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list)


class ArtifactVersionResponse(BaseSchema, TimestampMixin):
    """Artifact version response."""

    id: UUID
    artifact_id: UUID
    version: int
    digest: str
    storage_uri: str
    size_bytes: int
    manifest: dict[str, Any]
    metadata: dict[str, Any]
    source_run_id: Optional[UUID]
    aliases: list[str]
    created_by_id: Optional[UUID]


class ArtifactVersionDetail(ArtifactVersionResponse):
    """Detailed artifact version with lineage."""

    artifact_name: str
    artifact_type: str
    source_artifacts: list["ArtifactVersionResponse"] = []


# Upload schemas
class ArtifactUploadRequest(BaseModel):
    """Request to upload artifact files."""

    artifact_name: str
    artifact_type: str = "other"
    project_id: UUID
    run_id: Optional[UUID] = None
    files: list[str]  # File paths/names
    metadata: dict[str, Any] = Field(default_factory=dict)


class ArtifactUploadResponse(BaseModel):
    """Response with pre-signed upload URLs."""

    artifact_id: UUID
    version: int
    upload_urls: dict[str, str]  # filename -> presigned URL
    expires_at: datetime


class ArtifactDownloadRequest(BaseModel):
    """Request to download artifact."""

    artifact_id: UUID
    version: Optional[int] = None  # Latest if not specified


class ArtifactDownloadResponse(BaseModel):
    """Response with pre-signed download URLs."""

    artifact_id: UUID
    version: int
    download_urls: dict[str, str]  # filename -> presigned URL
    expires_at: datetime


ArtifactWithVersions.model_rebuild()
ArtifactVersionDetail.model_rebuild()
