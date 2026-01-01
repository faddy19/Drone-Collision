"""Organization schemas."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import BaseSchema, TimestampMixin


class OrganizationBase(BaseModel):
    """Base organization schema."""

    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None


class OrganizationCreate(OrganizationBase):
    """Organization creation schema."""

    slug: str = Field(..., min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")
    data_region: str = Field(default="eu-central-1")
    retention_days: int = Field(default=730, ge=30)


class OrganizationUpdate(BaseModel):
    """Organization update schema."""

    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    settings: Optional[dict[str, Any]] = None
    retention_days: Optional[int] = Field(None, ge=30)


class OrganizationResponse(BaseSchema, TimestampMixin):
    """Organization response schema."""

    id: UUID
    name: str
    slug: str
    description: Optional[str]
    owner_id: UUID
    settings: dict[str, Any]
    data_region: str
    retention_days: int


class OrganizationWithStats(OrganizationResponse):
    """Organization with usage statistics."""

    project_count: int = 0
    member_count: int = 0
    total_runs: int = 0


class MembershipCreate(BaseModel):
    """Add member to organization."""

    user_email: str
    role: str = Field(default="viewer", pattern=r"^(owner|admin|editor|viewer)$")


class MembershipUpdate(BaseModel):
    """Update membership role."""

    role: str = Field(..., pattern=r"^(owner|admin|editor|viewer)$")


class MembershipResponse(BaseSchema):
    """Membership response."""

    user_id: UUID
    user_email: str
    user_name: Optional[str]
    role: str
    joined_at: datetime
