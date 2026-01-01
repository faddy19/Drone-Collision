"""User, Organization, and RBAC models."""

from datetime import datetime, timezone
from enum import Enum as PyEnum
from typing import Optional
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

from app.db.base import Base, TimestampMixin, UUIDMixin, SoftDeleteMixin


class RoleType(str, PyEnum):
    """Role types for RBAC."""
    OWNER = "owner"
    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"


class User(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """User account model."""

    __tablename__ = "users"

    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=True)  # Null for OIDC users
    full_name = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    is_superuser = Column(Boolean, default=False, nullable=False)
    email_verified = Column(Boolean, default=False, nullable=False)

    # OIDC fields
    oidc_provider = Column(String(100), nullable=True)
    oidc_subject = Column(String(255), nullable=True)

    # GDPR consent
    privacy_consent_at = Column(DateTime(timezone=True), nullable=True)
    marketing_consent = Column(Boolean, default=False, nullable=False)

    # Preferences
    preferences = Column(JSONB, default=dict, nullable=False)

    # Relationships
    memberships = relationship("Membership", back_populates="user", cascade="all, delete-orphan")
    owned_organizations = relationship("Organization", back_populates="owner")

    __table_args__ = (
        UniqueConstraint("oidc_provider", "oidc_subject", name="uq_user_oidc"),
    )


class Organization(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """Organization/workspace model."""

    __tablename__ = "organizations"

    name = Column(String(255), nullable=False)
    slug = Column(String(100), unique=True, index=True, nullable=False)
    description = Column(Text, nullable=True)

    # Owner
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    owner = relationship("User", back_populates="owned_organizations")

    # Settings
    settings = Column(JSONB, default=dict, nullable=False)

    # EU Compliance
    data_region = Column(String(50), default="eu-central-1", nullable=False)
    retention_days = Column(Integer, default=730, nullable=False)  # 2 years default

    # Relationships
    memberships = relationship("Membership", back_populates="organization", cascade="all, delete-orphan")
    projects = relationship("Project", back_populates="organization", cascade="all, delete-orphan")


# Fix missing import
from sqlalchemy import Integer


class Role(Base, UUIDMixin, TimestampMixin):
    """Custom role definitions (beyond default roles)."""

    __tablename__ = "roles"

    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    permissions = Column(JSONB, default=list, nullable=False)

    # Relationships
    organization = relationship("Organization")

    __table_args__ = (
        UniqueConstraint("organization_id", "name", name="uq_role_org_name"),
    )


class Membership(Base, UUIDMixin, TimestampMixin):
    """User membership in an organization."""

    __tablename__ = "memberships"

    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    role = Column(Enum(RoleType), default=RoleType.VIEWER, nullable=False)

    # Optional custom role
    custom_role_id = Column(UUID(as_uuid=True), ForeignKey("roles.id"), nullable=True)

    # Relationships
    user = relationship("User", back_populates="memberships")
    organization = relationship("Organization", back_populates="memberships")
    custom_role = relationship("Role")

    __table_args__ = (
        UniqueConstraint("user_id", "organization_id", name="uq_membership_user_org"),
    )
