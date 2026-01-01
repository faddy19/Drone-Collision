"""User schemas."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import BaseSchema, TimestampMixin


class UserBase(BaseModel):
    """Base user schema."""

    email: EmailStr
    full_name: Optional[str] = None


class UserCreate(UserBase):
    """User creation schema."""

    password: str = Field(..., min_length=8)
    privacy_consent: bool = True


class UserUpdate(BaseModel):
    """User update schema."""

    email: Optional[EmailStr] = None
    full_name: Optional[str] = None
    preferences: Optional[dict[str, Any]] = None


class UserResponse(BaseSchema, TimestampMixin):
    """User response schema."""

    id: UUID
    email: EmailStr
    full_name: Optional[str]
    is_active: bool
    email_verified: bool
    preferences: dict[str, Any]


class UserInDB(UserResponse):
    """User in database (includes hashed password)."""

    hashed_password: Optional[str]
    is_superuser: bool


class UserProfile(BaseSchema):
    """User profile with organization memberships."""

    id: UUID
    email: EmailStr
    full_name: Optional[str]
    is_active: bool
    organizations: list["OrganizationMembership"]


class OrganizationMembership(BaseSchema):
    """User's membership in an organization."""

    organization_id: UUID
    organization_name: str
    organization_slug: str
    role: str


UserProfile.model_rebuild()
