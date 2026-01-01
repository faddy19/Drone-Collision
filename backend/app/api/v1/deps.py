"""API dependencies for authentication and authorization."""

from typing import Annotated, Optional
from uuid import UUID

from fastapi import Depends, HTTPException, status, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core.security import decode_token, validate_token_type
from app.db import get_db
from app.models.user import User, Membership, RoleType

# HTTP Bearer security scheme
security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(security)],
    db: Session = Depends(get_db),
) -> User:
    """Get current authenticated user from JWT token."""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_token(credentials.credentials)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not validate_token_type(payload, "access"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(User).filter(User.id == payload["sub"]).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled",
        )

    return user


async def get_current_user_optional(
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(security)],
    db: Session = Depends(get_db),
) -> Optional[User]:
    """Get current user if authenticated, None otherwise."""
    if not credentials:
        return None

    payload = decode_token(credentials.credentials)
    if not payload or not validate_token_type(payload, "access"):
        return None

    user = db.query(User).filter(User.id == payload["sub"]).first()
    if not user or not user.is_active:
        return None

    return user


async def get_current_superuser(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Require superuser privileges."""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Superuser privileges required",
        )
    return current_user


class OrganizationPermission:
    """Dependency for checking organization permissions."""

    def __init__(self, min_role: RoleType = RoleType.VIEWER):
        self.min_role = min_role

    async def __call__(
        self,
        org_id: UUID,
        current_user: Annotated[User, Depends(get_current_user)],
        db: Session = Depends(get_db),
    ) -> Membership:
        """Check user has required role in organization."""
        # Superusers bypass role checks
        if current_user.is_superuser:
            # Return a fake membership with owner role
            membership = Membership(
                user_id=current_user.id,
                organization_id=org_id,
                role=RoleType.OWNER,
            )
            return membership

        membership = (
            db.query(Membership)
            .filter(
                Membership.user_id == current_user.id,
                Membership.organization_id == org_id,
            )
            .first()
        )

        if not membership:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not a member of this organization",
            )

        # Role hierarchy: owner > admin > editor > viewer
        role_order = {
            RoleType.VIEWER: 0,
            RoleType.EDITOR: 1,
            RoleType.ADMIN: 2,
            RoleType.OWNER: 3,
        }

        if role_order[membership.role] < role_order[self.min_role]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires {self.min_role.value} role or higher",
            )

        return membership


# Dependency instances for common permission levels
require_viewer = OrganizationPermission(RoleType.VIEWER)
require_editor = OrganizationPermission(RoleType.EDITOR)
require_admin = OrganizationPermission(RoleType.ADMIN)
require_owner = OrganizationPermission(RoleType.OWNER)


# Request context
async def get_request_id(
    x_request_id: Annotated[Optional[str], Header()] = None,
) -> Optional[str]:
    """Get request ID from header."""
    return x_request_id


# Type aliases for cleaner dependency injection
CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[Optional[User], Depends(get_current_user_optional)]
SuperUser = Annotated[User, Depends(get_current_superuser)]
DB = Annotated[Session, Depends(get_db)]
