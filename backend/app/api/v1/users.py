"""User management endpoints."""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, status, Query

from app.api.v1.deps import DB, CurrentUser, SuperUser
from app.core.security import get_password_hash
from app.models.user import User, Membership
from app.schemas.user import UserCreate, UserUpdate, UserResponse, UserProfile
from app.schemas.common import PaginatedResponse

router = APIRouter()


@router.get("", response_model=PaginatedResponse[UserResponse])
async def list_users(
    db: DB,
    current_user: SuperUser,  # Only superusers can list all users
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
):
    """List all users (superuser only)."""
    query = db.query(User).filter(User.deleted_at.is_(None))

    if search:
        query = query.filter(
            User.email.ilike(f"%{search}%") | User.full_name.ilike(f"%{search}%")
        )

    total = query.count()
    users = query.offset((page - 1) * page_size).limit(page_size).all()

    return PaginatedResponse(
        items=users,
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size,
    )


@router.get("/me", response_model=UserProfile)
async def get_my_profile(current_user: CurrentUser, db: DB):
    """Get current user's profile with organization memberships."""
    memberships = (
        db.query(Membership)
        .filter(Membership.user_id == current_user.id)
        .all()
    )

    org_memberships = []
    for m in memberships:
        org_memberships.append({
            "organization_id": m.organization_id,
            "organization_name": m.organization.name,
            "organization_slug": m.organization.slug,
            "role": m.role.value,
        })

    return UserProfile(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        is_active=current_user.is_active,
        organizations=org_memberships,
    )


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(user_id: UUID, db: DB, current_user: CurrentUser):
    """Get a specific user's public information."""
    user = db.query(User).filter(
        User.id == user_id,
        User.deleted_at.is_(None),
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return user


@router.patch("/me", response_model=UserResponse)
async def update_my_profile(
    update: UserUpdate,
    current_user: CurrentUser,
    db: DB,
):
    """Update current user's profile."""
    if update.email and update.email != current_user.email:
        # Check if email is taken
        existing = db.query(User).filter(User.email == update.email).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already in use",
            )
        current_user.email = update.email
        current_user.email_verified = False  # Re-verify on email change

    if update.full_name is not None:
        current_user.full_name = update.full_name

    if update.preferences is not None:
        current_user.preferences = update.preferences

    db.commit()
    db.refresh(current_user)
    return current_user


@router.delete("/me")
async def delete_my_account(current_user: CurrentUser, db: DB):
    """Delete current user's account (GDPR right to be forgotten).

    This performs a soft delete. Actual data deletion is handled
    asynchronously to ensure compliance with retention requirements.
    """
    from datetime import datetime, timezone

    current_user.deleted_at = datetime.now(timezone.utc)
    current_user.is_active = False
    # Anonymize PII
    current_user.email = f"deleted_{current_user.id}@deleted.local"
    current_user.full_name = None
    current_user.hashed_password = None

    db.commit()

    return {"message": "Account scheduled for deletion"}
