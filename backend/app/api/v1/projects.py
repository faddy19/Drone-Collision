"""Project management endpoints."""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, status, Query

from app.api.v1.deps import DB, CurrentUser
from app.models.user import Membership, RoleType
from app.models.project import Project
from app.schemas.project import (
    ProjectCreate,
    ProjectUpdate,
    ProjectResponse,
    ProjectWithRuns,
)
from app.schemas.common import PaginatedResponse

router = APIRouter()


@router.get("", response_model=PaginatedResponse[ProjectResponse])
async def list_projects(
    current_user: CurrentUser,
    db: DB,
    org_id: Optional[UUID] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
):
    """List projects accessible to the current user."""
    # Get user's organization memberships
    memberships = db.query(Membership).filter(
        Membership.user_id == current_user.id
    ).all()
    org_ids = [m.organization_id for m in memberships]

    # Filter by org if specified
    if org_id:
        if org_id not in org_ids and not current_user.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not a member of this organization",
            )
        org_ids = [org_id]

    query = db.query(Project).filter(
        Project.organization_id.in_(org_ids),
        Project.deleted_at.is_(None),
    )

    if search:
        query = query.filter(
            Project.name.ilike(f"%{search}%") | Project.slug.ilike(f"%{search}%")
        )

    total = query.count()
    projects = (
        query.order_by(Project.updated_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return PaginatedResponse(
        items=projects,
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size,
    )


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    org_id: UUID,
    project: ProjectCreate,
    current_user: CurrentUser,
    db: DB,
):
    """Create a new project in an organization."""
    # Check membership and at least editor role
    membership = db.query(Membership).filter(
        Membership.user_id == current_user.id,
        Membership.organization_id == org_id,
    ).first()

    if not membership or membership.role not in [RoleType.EDITOR, RoleType.ADMIN, RoleType.OWNER]:
        if not current_user.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Editor role or higher required",
            )

    # Check slug uniqueness within org
    existing = db.query(Project).filter(
        Project.organization_id == org_id,
        Project.slug == project.slug,
        Project.deleted_at.is_(None),
    ).first()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Project slug already exists in this organization",
        )

    new_project = Project(
        organization_id=org_id,
        name=project.name,
        slug=project.slug,
        description=project.description,
        is_public=project.is_public,
        settings=project.settings or {},
    )
    db.add(new_project)
    db.commit()
    db.refresh(new_project)

    return new_project


@router.get("/{project_id}", response_model=ProjectWithRuns)
async def get_project(
    project_id: UUID,
    current_user: CurrentUser,
    db: DB,
):
    """Get project details with recent runs."""
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.deleted_at.is_(None),
    ).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )

    # Check access
    if not project.is_public:
        membership = db.query(Membership).filter(
            Membership.user_id == current_user.id,
            Membership.organization_id == project.organization_id,
        ).first()

        if not membership and not current_user.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied",
            )

    # Get recent runs
    from app.models.run import Run
    recent_runs = (
        db.query(Run)
        .filter(Run.project_id == project_id, Run.deleted_at.is_(None))
        .order_by(Run.created_at.desc())
        .limit(10)
        .all()
    )

    run_summaries = [
        {
            "id": r.id,
            "run_id": r.run_id,
            "name": r.name,
            "status": r.status.value,
            "created_at": r.created_at,
        }
        for r in recent_runs
    ]

    return ProjectWithRuns(
        **project.__dict__,
        recent_runs=run_summaries,
    )


@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: UUID,
    update: ProjectUpdate,
    current_user: CurrentUser,
    db: DB,
):
    """Update project settings."""
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.deleted_at.is_(None),
    ).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )

    # Check editor+ permission
    membership = db.query(Membership).filter(
        Membership.user_id == current_user.id,
        Membership.organization_id == project.organization_id,
    ).first()

    if not membership or membership.role not in [RoleType.EDITOR, RoleType.ADMIN, RoleType.OWNER]:
        if not current_user.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Editor role or higher required",
            )

    if update.name is not None:
        project.name = update.name
    if update.description is not None:
        project.description = update.description
    if update.is_public is not None:
        project.is_public = update.is_public
    if update.settings is not None:
        project.settings = update.settings

    db.commit()
    db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: UUID,
    current_user: CurrentUser,
    db: DB,
):
    """Delete a project (admin+ required)."""
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.deleted_at.is_(None),
    ).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )

    # Check admin+ permission
    membership = db.query(Membership).filter(
        Membership.user_id == current_user.id,
        Membership.organization_id == project.organization_id,
    ).first()

    if not membership or membership.role not in [RoleType.ADMIN, RoleType.OWNER]:
        if not current_user.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin role or higher required",
            )

    from datetime import datetime, timezone
    project.deleted_at = datetime.now(timezone.utc)
    db.commit()


# Lookup by org/project slug
@router.get("/by-slug/{org_slug}/{project_slug}", response_model=ProjectResponse)
async def get_project_by_slug(
    org_slug: str,
    project_slug: str,
    current_user: CurrentUser,
    db: DB,
):
    """Get project by organization and project slug."""
    from app.models.user import Organization

    org = db.query(Organization).filter(
        Organization.slug == org_slug,
        Organization.deleted_at.is_(None),
    ).first()

    if not org:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )

    project = db.query(Project).filter(
        Project.organization_id == org.id,
        Project.slug == project_slug,
        Project.deleted_at.is_(None),
    ).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )

    # Check access
    if not project.is_public:
        membership = db.query(Membership).filter(
            Membership.user_id == current_user.id,
            Membership.organization_id == org.id,
        ).first()

        if not membership and not current_user.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied",
            )

    return project
