"""Artifact management endpoints."""

from datetime import datetime, timezone, timedelta
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, status, Query, UploadFile, File

from app.api.v1.deps import DB, CurrentUser
from app.models.user import Membership, RoleType
from app.models.project import Project
from app.models.artifact import Artifact, ArtifactVersion
from app.schemas.artifact import (
    ArtifactCreate,
    ArtifactUpdate,
    ArtifactResponse,
    ArtifactWithVersions,
    ArtifactVersionCreate,
    ArtifactVersionResponse,
    ArtifactUploadRequest,
    ArtifactUploadResponse,
    ArtifactDownloadResponse,
)
from app.schemas.common import PaginatedResponse

router = APIRouter()


@router.get("", response_model=PaginatedResponse[ArtifactResponse])
async def list_artifacts(
    project_id: UUID,
    current_user: CurrentUser,
    db: DB,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    type_filter: Optional[str] = None,
    search: Optional[str] = None,
):
    """List artifacts in a project."""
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

    query = db.query(Artifact).filter(
        Artifact.project_id == project_id,
        Artifact.deleted_at.is_(None),
    )

    if type_filter:
        query = query.filter(Artifact.type == type_filter)

    if search:
        query = query.filter(Artifact.name.ilike(f"%{search}%"))

    total = query.count()
    artifacts = (
        query.order_by(Artifact.updated_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return PaginatedResponse(
        items=artifacts,
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size,
    )


@router.post("", response_model=ArtifactResponse, status_code=status.HTTP_201_CREATED)
async def create_artifact(
    artifact: ArtifactCreate,
    current_user: CurrentUser,
    db: DB,
):
    """Create a new artifact."""
    project = db.query(Project).filter(
        Project.id == artifact.project_id,
        Project.deleted_at.is_(None),
    ).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )

    # Check write access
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

    # Check for existing artifact with same name
    existing = db.query(Artifact).filter(
        Artifact.project_id == artifact.project_id,
        Artifact.name == artifact.name,
        Artifact.deleted_at.is_(None),
    ).first()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Artifact with this name already exists",
        )

    new_artifact = Artifact(
        project_id=artifact.project_id,
        name=artifact.name,
        type=artifact.type,
        description=artifact.description,
        metadata=artifact.metadata,
    )
    db.add(new_artifact)

    # Update project artifact count
    project.artifact_count += 1

    db.commit()
    db.refresh(new_artifact)

    return new_artifact


@router.get("/{artifact_id}", response_model=ArtifactWithVersions)
async def get_artifact(
    artifact_id: UUID,
    current_user: CurrentUser,
    db: DB,
):
    """Get artifact with versions."""
    artifact = db.query(Artifact).filter(
        Artifact.id == artifact_id,
        Artifact.deleted_at.is_(None),
    ).first()

    if not artifact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Artifact not found",
        )

    # Check access
    project = db.query(Project).filter(Project.id == artifact.project_id).first()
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

    versions = (
        db.query(ArtifactVersion)
        .filter(
            ArtifactVersion.artifact_id == artifact_id,
            ArtifactVersion.deleted_at.is_(None),
        )
        .order_by(ArtifactVersion.version.desc())
        .all()
    )

    return ArtifactWithVersions(
        **artifact.__dict__,
        versions=[ArtifactVersionResponse(**v.__dict__) for v in versions],
    )


@router.post("/{artifact_id}/versions", response_model=ArtifactVersionResponse, status_code=status.HTTP_201_CREATED)
async def create_artifact_version(
    artifact_id: UUID,
    version_data: ArtifactVersionCreate,
    current_user: CurrentUser,
    db: DB,
):
    """Create a new artifact version."""
    artifact = db.query(Artifact).filter(
        Artifact.id == artifact_id,
        Artifact.deleted_at.is_(None),
    ).first()

    if not artifact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Artifact not found",
        )

    # Check write access
    project = db.query(Project).filter(Project.id == artifact.project_id).first()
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

    # Increment version
    new_version_num = artifact.latest_version + 1

    version = ArtifactVersion(
        artifact_id=artifact_id,
        version=new_version_num,
        digest=version_data.digest,
        storage_uri=version_data.storage_uri,
        size_bytes=version_data.size_bytes,
        manifest=version_data.manifest,
        metadata=version_data.metadata,
        source_run_id=version_data.source_run_id,
        source_artifact_ids=version_data.source_artifact_ids,
        aliases=version_data.aliases,
        created_by_id=current_user.id,
    )
    db.add(version)

    # Update artifact latest version
    artifact.latest_version = new_version_num

    db.commit()
    db.refresh(version)

    return version


@router.get("/{artifact_id}/versions/{version}", response_model=ArtifactVersionResponse)
async def get_artifact_version(
    artifact_id: UUID,
    version: int,
    current_user: CurrentUser,
    db: DB,
):
    """Get a specific artifact version."""
    artifact = db.query(Artifact).filter(
        Artifact.id == artifact_id,
        Artifact.deleted_at.is_(None),
    ).first()

    if not artifact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Artifact not found",
        )

    # Check access
    project = db.query(Project).filter(Project.id == artifact.project_id).first()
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

    artifact_version = db.query(ArtifactVersion).filter(
        ArtifactVersion.artifact_id == artifact_id,
        ArtifactVersion.version == version,
        ArtifactVersion.deleted_at.is_(None),
    ).first()

    if not artifact_version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Artifact version not found",
        )

    return artifact_version


@router.post("/upload", response_model=ArtifactUploadResponse)
async def request_upload(
    request: ArtifactUploadRequest,
    current_user: CurrentUser,
    db: DB,
):
    """Request pre-signed URLs for uploading artifact files."""
    from app.services.storage import get_storage_service

    project = db.query(Project).filter(
        Project.id == request.project_id,
        Project.deleted_at.is_(None),
    ).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )

    # Check write access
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

    # Find or create artifact
    artifact = db.query(Artifact).filter(
        Artifact.project_id == request.project_id,
        Artifact.name == request.artifact_name,
        Artifact.deleted_at.is_(None),
    ).first()

    if not artifact:
        artifact = Artifact(
            project_id=request.project_id,
            name=request.artifact_name,
            type=request.artifact_type,
            metadata=request.metadata,
        )
        db.add(artifact)
        project.artifact_count += 1
        db.flush()

    # Create new version
    new_version = artifact.latest_version + 1
    artifact.latest_version = new_version

    db.commit()
    db.refresh(artifact)

    # Generate pre-signed upload URLs
    storage = get_storage_service()
    upload_urls = {}
    expires_at = datetime.now(timezone.utc) + timedelta(hours=1)

    for filename in request.files:
        object_key = f"artifacts/{artifact.id}/v{new_version}/{filename}"
        upload_urls[filename] = storage.generate_presigned_upload_url(
            object_key,
            expires_in=3600,
        )

    return ArtifactUploadResponse(
        artifact_id=artifact.id,
        version=new_version,
        upload_urls=upload_urls,
        expires_at=expires_at,
    )


@router.post("/{artifact_id}/download", response_model=ArtifactDownloadResponse)
async def request_download(
    artifact_id: UUID,
    current_user: CurrentUser,
    db: DB,
    version: Optional[int] = None,
):
    """Request pre-signed URLs for downloading artifact files."""
    from app.services.storage import get_storage_service

    artifact = db.query(Artifact).filter(
        Artifact.id == artifact_id,
        Artifact.deleted_at.is_(None),
    ).first()

    if not artifact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Artifact not found",
        )

    # Check access
    project = db.query(Project).filter(Project.id == artifact.project_id).first()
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

    # Get version
    version_num = version or artifact.latest_version
    artifact_version = db.query(ArtifactVersion).filter(
        ArtifactVersion.artifact_id == artifact_id,
        ArtifactVersion.version == version_num,
        ArtifactVersion.deleted_at.is_(None),
    ).first()

    if not artifact_version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Artifact version not found",
        )

    # Generate download URLs from manifest
    storage = get_storage_service()
    download_urls = {}
    expires_at = datetime.now(timezone.utc) + timedelta(hours=1)

    for filename in artifact_version.manifest.get("files", []):
        object_key = f"artifacts/{artifact.id}/v{version_num}/{filename}"
        download_urls[filename] = storage.generate_presigned_download_url(
            object_key,
            expires_in=3600,
        )

    return ArtifactDownloadResponse(
        artifact_id=artifact.id,
        version=version_num,
        download_urls=download_urls,
        expires_at=expires_at,
    )


@router.delete("/{artifact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_artifact(
    artifact_id: UUID,
    current_user: CurrentUser,
    db: DB,
):
    """Delete an artifact (admin+ required)."""
    artifact = db.query(Artifact).filter(
        Artifact.id == artifact_id,
        Artifact.deleted_at.is_(None),
    ).first()

    if not artifact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Artifact not found",
        )

    # Check admin+ access
    project = db.query(Project).filter(Project.id == artifact.project_id).first()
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

    artifact.deleted_at = datetime.now(timezone.utc)
    db.commit()
