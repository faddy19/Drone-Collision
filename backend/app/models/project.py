"""Project model."""

from sqlalchemy import Column, ForeignKey, String, Text, Boolean, Integer
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

from app.db.base import Base, TimestampMixin, UUIDMixin, SoftDeleteMixin


class Project(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """Project model - container for runs, artifacts, and models."""

    __tablename__ = "projects"

    organization_id = Column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id"),
        nullable=False,
        index=True,
    )
    name = Column(String(255), nullable=False)
    slug = Column(String(100), nullable=False, index=True)
    description = Column(Text, nullable=True)

    # Visibility
    is_public = Column(Boolean, default=False, nullable=False)

    # Settings
    settings = Column(JSONB, default=dict, nullable=False)

    # Counters (denormalized for performance)
    run_count = Column(Integer, default=0, nullable=False)
    artifact_count = Column(Integer, default=0, nullable=False)

    # Relationships
    organization = relationship("Organization", back_populates="projects")
    runs = relationship("Run", back_populates="project", cascade="all, delete-orphan")
    artifacts = relationship("Artifact", back_populates="project", cascade="all, delete-orphan")
    models = relationship("Model", back_populates="project", cascade="all, delete-orphan")

    __table_args__ = (
        # Unique slug within organization
        {"schema": None},
    )
