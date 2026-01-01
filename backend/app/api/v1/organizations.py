"""Organization management endpoints."""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, status, Query

from app.api.v1.deps import DB, CurrentUser, require_admin, require_owner
from app.models.user import Organization, Membership, User, RoleType
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationUpdate,
    OrganizationResponse,
    OrganizationWithStats,
    MembershipCreate,
    MembershipUpdate,
    MembershipResponse,
)
from app.schemas.common import PaginatedResponse

router = APIRouter()


@router.get("", response_model=list[OrganizationResponse])
async def list_my_organizations(current_user: CurrentUser, db: DB):
    """List organizations the current user is a member of."""
    memberships = (
        db.query(Membership)
        .filter(Membership.user_id == current_user.id)
        .all()
    )

    org_ids = [m.organization_id for m in memberships]
    orgs = (
        db.query(Organization)
        .filter(
            Organization.id.in_(org_ids),
            Organization.deleted_at.is_(None),
        )
        .all()
    )

    return orgs


@router.post("", response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED)
async def create_organization(
    org: OrganizationCreate,
    current_user: CurrentUser,
    db: DB,
):
    """Create a new organization."""
    # Check slug uniqueness
    existing = (
        db.query(Organization)
        .filter(Organization.slug == org.slug)
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Organization slug already taken",
        )

    # Create organization
    organization = Organization(
        name=org.name,
        slug=org.slug,
        description=org.description,
        owner_id=current_user.id,
        data_region=org.data_region,
        retention_days=org.retention_days,
    )
    db.add(organization)
    db.flush()

    # Add creator as owner
    membership = Membership(
        user_id=current_user.id,
        organization_id=organization.id,
        role=RoleType.OWNER,
    )
    db.add(membership)
    db.commit()
    db.refresh(organization)

    return organization


@router.get("/{org_id}", response_model=OrganizationWithStats)
async def get_organization(
    org_id: UUID,
    current_user: CurrentUser,
    db: DB,
):
    """Get organization details with statistics."""
    # Check membership
    membership = (
        db.query(Membership)
        .filter(
            Membership.user_id == current_user.id,
            Membership.organization_id == org_id,
        )
        .first()
    )

    if not membership and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not a member of this organization",
        )

    org = (
        db.query(Organization)
        .filter(
            Organization.id == org_id,
            Organization.deleted_at.is_(None),
        )
        .first()
    )

    if not org:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )

    # Get stats
    from app.models.project import Project
    from app.models.run import Run

    project_count = db.query(Project).filter(
        Project.organization_id == org_id,
        Project.deleted_at.is_(None),
    ).count()

    member_count = db.query(Membership).filter(
        Membership.organization_id == org_id,
    ).count()

    total_runs = db.query(Run).join(Project).filter(
        Project.organization_id == org_id,
        Run.deleted_at.is_(None),
    ).count()

    return OrganizationWithStats(
        **org.__dict__,
        project_count=project_count,
        member_count=member_count,
        total_runs=total_runs,
    )


@router.patch("/{org_id}", response_model=OrganizationResponse)
async def update_organization(
    org_id: UUID,
    update: OrganizationUpdate,
    current_user: CurrentUser,
    db: DB,
):
    """Update organization (admin+ required)."""
    # Check admin permission
    membership = (
        db.query(Membership)
        .filter(
            Membership.user_id == current_user.id,
            Membership.organization_id == org_id,
        )
        .first()
    )

    if not membership or membership.role not in [RoleType.ADMIN, RoleType.OWNER]:
        if not current_user.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin or owner role required",
            )

    org = db.query(Organization).filter(
        Organization.id == org_id,
        Organization.deleted_at.is_(None),
    ).first()

    if not org:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )

    if update.name is not None:
        org.name = update.name
    if update.description is not None:
        org.description = update.description
    if update.settings is not None:
        org.settings = update.settings
    if update.retention_days is not None:
        org.retention_days = update.retention_days

    db.commit()
    db.refresh(org)
    return org


@router.delete("/{org_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_organization(
    org_id: UUID,
    current_user: CurrentUser,
    db: DB,
):
    """Delete organization (owner only)."""
    membership = (
        db.query(Membership)
        .filter(
            Membership.user_id == current_user.id,
            Membership.organization_id == org_id,
        )
        .first()
    )

    if not membership or membership.role != RoleType.OWNER:
        if not current_user.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Owner role required",
            )

    org = db.query(Organization).filter(
        Organization.id == org_id,
        Organization.deleted_at.is_(None),
    ).first()

    if not org:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )

    from datetime import datetime, timezone
    org.deleted_at = datetime.now(timezone.utc)
    db.commit()


# Membership management
@router.get("/{org_id}/members", response_model=list[MembershipResponse])
async def list_members(
    org_id: UUID,
    current_user: CurrentUser,
    db: DB,
):
    """List organization members."""
    # Check membership
    membership = (
        db.query(Membership)
        .filter(
            Membership.user_id == current_user.id,
            Membership.organization_id == org_id,
        )
        .first()
    )

    if not membership and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not a member of this organization",
        )

    memberships = (
        db.query(Membership)
        .filter(Membership.organization_id == org_id)
        .all()
    )

    result = []
    for m in memberships:
        result.append(MembershipResponse(
            user_id=m.user_id,
            user_email=m.user.email,
            user_name=m.user.full_name,
            role=m.role.value,
            joined_at=m.created_at,
        ))

    return result


@router.post("/{org_id}/members", response_model=MembershipResponse, status_code=status.HTTP_201_CREATED)
async def add_member(
    org_id: UUID,
    member: MembershipCreate,
    current_user: CurrentUser,
    db: DB,
):
    """Add a member to organization (admin+ required)."""
    # Check admin permission
    membership = (
        db.query(Membership)
        .filter(
            Membership.user_id == current_user.id,
            Membership.organization_id == org_id,
        )
        .first()
    )

    if not membership or membership.role not in [RoleType.ADMIN, RoleType.OWNER]:
        if not current_user.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin or owner role required",
            )

    # Find user by email
    user = db.query(User).filter(User.email == member.user_email).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    # Check if already a member
    existing = (
        db.query(Membership)
        .filter(
            Membership.user_id == user.id,
            Membership.organization_id == org_id,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is already a member",
        )

    # Create membership
    new_membership = Membership(
        user_id=user.id,
        organization_id=org_id,
        role=RoleType(member.role),
    )
    db.add(new_membership)
    db.commit()
    db.refresh(new_membership)

    return MembershipResponse(
        user_id=user.id,
        user_email=user.email,
        user_name=user.full_name,
        role=new_membership.role.value,
        joined_at=new_membership.created_at,
    )


@router.patch("/{org_id}/members/{user_id}", response_model=MembershipResponse)
async def update_member_role(
    org_id: UUID,
    user_id: UUID,
    update: MembershipUpdate,
    current_user: CurrentUser,
    db: DB,
):
    """Update member role (admin+ required, owner for owner changes)."""
    # Check permission
    my_membership = (
        db.query(Membership)
        .filter(
            Membership.user_id == current_user.id,
            Membership.organization_id == org_id,
        )
        .first()
    )

    new_role = RoleType(update.role)

    # Only owners can assign owner role
    if new_role == RoleType.OWNER:
        if not my_membership or my_membership.role != RoleType.OWNER:
            if not current_user.is_superuser:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only owners can assign owner role",
                )
    else:
        if not my_membership or my_membership.role not in [RoleType.ADMIN, RoleType.OWNER]:
            if not current_user.is_superuser:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Admin or owner role required",
                )

    # Get target membership
    target_membership = (
        db.query(Membership)
        .filter(
            Membership.user_id == user_id,
            Membership.organization_id == org_id,
        )
        .first()
    )

    if not target_membership:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Membership not found",
        )

    target_membership.role = new_role
    db.commit()
    db.refresh(target_membership)

    return MembershipResponse(
        user_id=target_membership.user_id,
        user_email=target_membership.user.email,
        user_name=target_membership.user.full_name,
        role=target_membership.role.value,
        joined_at=target_membership.created_at,
    )


@router.delete("/{org_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    org_id: UUID,
    user_id: UUID,
    current_user: CurrentUser,
    db: DB,
):
    """Remove a member from organization (admin+ required)."""
    # Check permission
    my_membership = (
        db.query(Membership)
        .filter(
            Membership.user_id == current_user.id,
            Membership.organization_id == org_id,
        )
        .first()
    )

    if not my_membership or my_membership.role not in [RoleType.ADMIN, RoleType.OWNER]:
        if not current_user.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin or owner role required",
            )

    # Get target membership
    target_membership = (
        db.query(Membership)
        .filter(
            Membership.user_id == user_id,
            Membership.organization_id == org_id,
        )
        .first()
    )

    if not target_membership:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Membership not found",
        )

    # Can't remove the last owner
    if target_membership.role == RoleType.OWNER:
        owner_count = (
            db.query(Membership)
            .filter(
                Membership.organization_id == org_id,
                Membership.role == RoleType.OWNER,
            )
            .count()
        )
        if owner_count <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot remove the last owner",
            )

    db.delete(target_membership)
    db.commit()
