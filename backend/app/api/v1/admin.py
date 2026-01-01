"""Admin endpoints for platform management."""

from datetime import datetime, timezone, timedelta
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, status, Query

from app.api.v1.deps import DB, SuperUser, CurrentUser
from app.models.user import User, Organization, Membership, RoleType
from app.models.project import Project
from app.models.run import Run
from app.models.audit import AuditLog
from app.models.gdpr import RetentionPolicy, DataExportRequest, ExportStatus
from app.schemas.common import PaginatedResponse

router = APIRouter()


# Audit logs
@router.get("/audit-logs")
async def list_audit_logs(
    current_user: CurrentUser,
    db: DB,
    org_id: Optional[UUID] = None,
    action: Optional[str] = None,
    object_type: Optional[str] = None,
    actor_id: Optional[UUID] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    """List audit logs (admin+)."""
    # Check admin access to at least one org or superuser
    if not current_user.is_superuser:
        admin_memberships = db.query(Membership).filter(
            Membership.user_id == current_user.id,
            Membership.role.in_([RoleType.ADMIN, RoleType.OWNER]),
        ).all()

        if not admin_memberships:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin role required",
            )

        allowed_org_ids = [m.organization_id for m in admin_memberships]

        if org_id and org_id not in allowed_org_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not an admin of this organization",
            )

        org_filter = allowed_org_ids
    else:
        org_filter = [org_id] if org_id else None

    query = db.query(AuditLog)

    if org_filter:
        query = query.filter(AuditLog.organization_id.in_(org_filter))

    if action:
        query = query.filter(AuditLog.action == action)

    if object_type:
        query = query.filter(AuditLog.object_type == object_type)

    if actor_id:
        query = query.filter(AuditLog.actor_id == actor_id)

    if start_date:
        query = query.filter(AuditLog.timestamp >= start_date)

    if end_date:
        query = query.filter(AuditLog.timestamp <= end_date)

    total = query.count()
    logs = (
        query.order_by(AuditLog.timestamp.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    results = []
    for log in logs:
        results.append({
            "id": str(log.id),
            "timestamp": log.timestamp.isoformat(),
            "actor_id": str(log.actor_id) if log.actor_id else None,
            "actor_type": log.actor_type,
            "action": log.action,
            "object_type": log.object_type,
            "object_id": log.object_id,
            "details": log.details,
            "ip_address": log.ip_address,
            "request_id": log.request_id,
        })

    return {
        "items": results,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


# Retention policies
@router.get("/retention-policies")
async def list_retention_policies(
    org_id: UUID,
    current_user: CurrentUser,
    db: DB,
):
    """List retention policies for an organization."""
    # Check admin access
    membership = db.query(Membership).filter(
        Membership.user_id == current_user.id,
        Membership.organization_id == org_id,
        Membership.role.in_([RoleType.ADMIN, RoleType.OWNER]),
    ).first()

    if not membership and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin role required",
        )

    policies = db.query(RetentionPolicy).filter(
        RetentionPolicy.organization_id == org_id
    ).all()

    return [
        {
            "id": str(p.id),
            "name": p.name,
            "description": p.description,
            "object_type": p.object_type,
            "retention_days": p.retention_days,
            "is_active": p.is_active == "true",
            "last_run_at": p.last_run_at.isoformat() if p.last_run_at else None,
            "items_processed": p.items_processed,
            "items_deleted": p.items_deleted,
        }
        for p in policies
    ]


@router.post("/retention-policies")
async def create_retention_policy(
    org_id: UUID,
    name: str,
    object_type: str,
    retention_days: int,
    current_user: CurrentUser,
    db: DB,
    description: Optional[str] = None,
):
    """Create a retention policy."""
    # Check admin access
    membership = db.query(Membership).filter(
        Membership.user_id == current_user.id,
        Membership.organization_id == org_id,
        Membership.role.in_([RoleType.ADMIN, RoleType.OWNER]),
    ).first()

    if not membership and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin role required",
        )

    # Validate object type
    valid_types = ["runs", "metrics", "artifacts", "audit_logs"]
    if object_type not in valid_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid object_type. Must be one of: {valid_types}",
        )

    # Minimum retention for GDPR compliance
    if retention_days < 30:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Minimum retention period is 30 days",
        )

    policy = RetentionPolicy(
        organization_id=org_id,
        name=name,
        description=description,
        object_type=object_type,
        retention_days=retention_days,
    )
    db.add(policy)
    db.commit()
    db.refresh(policy)

    return {
        "id": str(policy.id),
        "name": policy.name,
        "object_type": policy.object_type,
        "retention_days": policy.retention_days,
    }


@router.delete("/retention-policies/{policy_id}")
async def delete_retention_policy(
    policy_id: UUID,
    current_user: CurrentUser,
    db: DB,
):
    """Delete a retention policy."""
    policy = db.query(RetentionPolicy).filter(
        RetentionPolicy.id == policy_id
    ).first()

    if not policy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Policy not found",
        )

    # Check admin access
    membership = db.query(Membership).filter(
        Membership.user_id == current_user.id,
        Membership.organization_id == policy.organization_id,
        Membership.role.in_([RoleType.ADMIN, RoleType.OWNER]),
    ).first()

    if not membership and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin role required",
        )

    db.delete(policy)
    db.commit()

    return {"status": "deleted"}


# GDPR data exports
@router.post("/export-my-data")
async def request_data_export(
    current_user: CurrentUser,
    db: DB,
):
    """Request export of user's personal data (GDPR right to data portability)."""
    # Check for existing pending request
    existing = db.query(DataExportRequest).filter(
        DataExportRequest.user_id == current_user.id,
        DataExportRequest.status.in_([ExportStatus.PENDING, ExportStatus.PROCESSING]),
    ).first()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You already have a pending export request",
        )

    request = DataExportRequest(
        user_id=current_user.id,
        status=ExportStatus.PENDING,
        scope={"include_all": True},
    )
    db.add(request)
    db.commit()
    db.refresh(request)

    # TODO: Queue background job to process export

    return {
        "request_id": str(request.id),
        "status": request.status.value,
        "message": "Your data export request has been queued. You will receive an email when it's ready.",
    }


@router.get("/export-requests")
async def list_export_requests(
    current_user: CurrentUser,
    db: DB,
):
    """List user's data export requests."""
    requests = db.query(DataExportRequest).filter(
        DataExportRequest.user_id == current_user.id
    ).order_by(DataExportRequest.created_at.desc()).all()

    return [
        {
            "id": str(r.id),
            "status": r.status.value,
            "created_at": r.created_at.isoformat(),
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            "download_url": r.download_url if r.status == ExportStatus.COMPLETED else None,
            "expires_at": r.download_expires_at.isoformat() if r.download_expires_at else None,
        }
        for r in requests
    ]


# System stats (superuser only)
@router.get("/stats")
async def get_system_stats(
    current_user: SuperUser,
    db: DB,
):
    """Get system-wide statistics (superuser only)."""
    user_count = db.query(User).filter(User.deleted_at.is_(None)).count()
    org_count = db.query(Organization).filter(Organization.deleted_at.is_(None)).count()
    project_count = db.query(Project).filter(Project.deleted_at.is_(None)).count()
    run_count = db.query(Run).filter(Run.deleted_at.is_(None)).count()

    # Recent activity
    recent_runs = db.query(Run).filter(
        Run.created_at >= datetime.now(timezone.utc) - timedelta(days=7)
    ).count()

    return {
        "users": user_count,
        "organizations": org_count,
        "projects": project_count,
        "total_runs": run_count,
        "runs_last_7_days": recent_runs,
    }


# User management (superuser only)
@router.get("/users")
async def admin_list_users(
    current_user: SuperUser,
    db: DB,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    search: Optional[str] = None,
    is_active: Optional[bool] = None,
):
    """List all users (superuser only)."""
    query = db.query(User).filter(User.deleted_at.is_(None))

    if search:
        query = query.filter(
            User.email.ilike(f"%{search}%") | User.full_name.ilike(f"%{search}%")
        )

    if is_active is not None:
        query = query.filter(User.is_active == is_active)

    total = query.count()
    users = (
        query.order_by(User.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return {
        "items": [
            {
                "id": str(u.id),
                "email": u.email,
                "full_name": u.full_name,
                "is_active": u.is_active,
                "is_superuser": u.is_superuser,
                "created_at": u.created_at.isoformat(),
            }
            for u in users
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.patch("/users/{user_id}")
async def admin_update_user(
    user_id: UUID,
    current_user: SuperUser,
    db: DB,
    is_active: Optional[bool] = None,
    is_superuser: Optional[bool] = None,
):
    """Update user status (superuser only)."""
    user = db.query(User).filter(
        User.id == user_id,
        User.deleted_at.is_(None),
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if user.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot modify your own account",
        )

    if is_active is not None:
        user.is_active = is_active

    if is_superuser is not None:
        user.is_superuser = is_superuser

    db.commit()
    db.refresh(user)

    return {
        "id": str(user.id),
        "email": user.email,
        "is_active": user.is_active,
        "is_superuser": user.is_superuser,
    }
