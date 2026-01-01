"""Model registry endpoints."""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, status, Query

from app.api.v1.deps import DB, CurrentUser
from app.models.user import Membership, RoleType
from app.models.project import Project
from app.models.model_registry import Model, ModelVersion, ModelStage, ModelApproval, ApprovalStatus
from app.schemas.model_registry import (
    ModelCreate,
    ModelUpdate,
    ModelResponse,
    ModelWithVersions,
    ModelVersionCreate,
    ModelVersionUpdate,
    ModelVersionResponse,
    StageTransitionRequest,
    StageTransitionResponse,
    ApprovalRequest,
    ApprovalDecision,
    ApprovalResponse,
)
from app.schemas.common import PaginatedResponse

router = APIRouter()


@router.get("", response_model=PaginatedResponse[ModelResponse])
async def list_models(
    project_id: UUID,
    current_user: CurrentUser,
    db: DB,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
):
    """List registered models in a project."""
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

    query = db.query(Model).filter(
        Model.project_id == project_id,
        Model.deleted_at.is_(None),
    )

    if search:
        query = query.filter(Model.name.ilike(f"%{search}%"))

    total = query.count()
    models = (
        query.order_by(Model.updated_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return PaginatedResponse(
        items=models,
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size,
    )


@router.post("", response_model=ModelResponse, status_code=status.HTTP_201_CREATED)
async def create_model(
    model: ModelCreate,
    current_user: CurrentUser,
    db: DB,
):
    """Register a new model."""
    project = db.query(Project).filter(
        Project.id == model.project_id,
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

    # Check for duplicate name
    existing = db.query(Model).filter(
        Model.project_id == model.project_id,
        Model.name == model.name,
        Model.deleted_at.is_(None),
    ).first()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Model with this name already exists",
        )

    new_model = Model(
        project_id=model.project_id,
        name=model.name,
        description=model.description,
        metadata=model.metadata,
        tags=model.tags,
    )
    db.add(new_model)
    db.commit()
    db.refresh(new_model)

    return new_model


@router.get("/{model_id}", response_model=ModelWithVersions)
async def get_model(
    model_id: UUID,
    current_user: CurrentUser,
    db: DB,
):
    """Get model with versions."""
    model = db.query(Model).filter(
        Model.id == model_id,
        Model.deleted_at.is_(None),
    ).first()

    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Model not found",
        )

    # Check access
    project = db.query(Project).filter(Project.id == model.project_id).first()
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
        db.query(ModelVersion)
        .filter(
            ModelVersion.model_id == model_id,
            ModelVersion.deleted_at.is_(None),
        )
        .order_by(ModelVersion.created_at.desc())
        .all()
    )

    # Find staging and production versions
    staging_version = None
    production_version = None
    for v in versions:
        if v.stage == ModelStage.STAGING and not staging_version:
            staging_version = v
        if v.stage == ModelStage.PRODUCTION and not production_version:
            production_version = v

    return ModelWithVersions(
        **model.__dict__,
        versions=[ModelVersionResponse(**v.__dict__, stage=v.stage.value) for v in versions],
        staging_version=ModelVersionResponse(**staging_version.__dict__, stage=staging_version.stage.value) if staging_version else None,
        production_version=ModelVersionResponse(**production_version.__dict__, stage=production_version.stage.value) if production_version else None,
    )


@router.post("/{model_id}/versions", response_model=ModelVersionResponse, status_code=status.HTTP_201_CREATED)
async def create_model_version(
    model_id: UUID,
    version_data: ModelVersionCreate,
    current_user: CurrentUser,
    db: DB,
):
    """Create a new model version."""
    model = db.query(Model).filter(
        Model.id == model_id,
        Model.deleted_at.is_(None),
    ).first()

    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Model not found",
        )

    # Check write access
    project = db.query(Project).filter(Project.id == model.project_id).first()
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

    # Check for duplicate version
    existing = db.query(ModelVersion).filter(
        ModelVersion.model_id == model_id,
        ModelVersion.version == version_data.version,
        ModelVersion.deleted_at.is_(None),
    ).first()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Version already exists",
        )

    version = ModelVersion(
        model_id=model_id,
        version=version_data.version,
        artifact_version_id=version_data.artifact_version_id,
        stage=ModelStage.NONE,
        description=version_data.description,
        metadata=version_data.metadata,
        source_run_id=version_data.source_run_id,
        created_by_id=current_user.id,
    )
    db.add(version)
    db.commit()
    db.refresh(version)

    return ModelVersionResponse(**version.__dict__, stage=version.stage.value)


@router.post("/{model_id}/versions/{version}/transition", response_model=StageTransitionResponse)
async def transition_stage(
    model_id: UUID,
    version: str,
    request: StageTransitionRequest,
    current_user: CurrentUser,
    db: DB,
):
    """Transition a model version to a new stage."""
    model = db.query(Model).filter(
        Model.id == model_id,
        Model.deleted_at.is_(None),
    ).first()

    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Model not found",
        )

    model_version = db.query(ModelVersion).filter(
        ModelVersion.model_id == model_id,
        ModelVersion.version == version,
        ModelVersion.deleted_at.is_(None),
    ).first()

    if not model_version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Model version not found",
        )

    # Check permissions
    project = db.query(Project).filter(Project.id == model.project_id).first()
    membership = db.query(Membership).filter(
        Membership.user_id == current_user.id,
        Membership.organization_id == project.organization_id,
    ).first()

    new_stage = ModelStage(request.new_stage)
    old_stage = model_version.stage

    # Production transitions require admin+ or approval
    requires_approval = new_stage == ModelStage.PRODUCTION and not (
        current_user.is_superuser or
        (membership and membership.role in [RoleType.ADMIN, RoleType.OWNER])
    )

    if requires_approval:
        # Create approval request
        approval = ModelApproval(
            model_version_id=model_version.id,
            status=ApprovalStatus.PENDING,
            requested_stage=new_stage,
            comment=request.comment,
            requested_by_id=current_user.id,
        )
        db.add(approval)
        db.commit()
        db.refresh(approval)

        return StageTransitionResponse(
            model_version_id=model_version.id,
            old_stage=old_stage.value,
            new_stage=new_stage.value,
            requires_approval=True,
            approval_id=approval.id,
        )

    # Direct transition allowed
    # If transitioning to staging/production, demote any existing version in that stage
    if new_stage in [ModelStage.STAGING, ModelStage.PRODUCTION]:
        existing_in_stage = db.query(ModelVersion).filter(
            ModelVersion.model_id == model_id,
            ModelVersion.stage == new_stage,
            ModelVersion.id != model_version.id,
        ).all()
        for v in existing_in_stage:
            v.stage = ModelStage.ARCHIVED if new_stage == ModelStage.PRODUCTION else ModelStage.NONE

    model_version.stage = new_stage
    db.commit()

    return StageTransitionResponse(
        model_version_id=model_version.id,
        old_stage=old_stage.value,
        new_stage=new_stage.value,
        requires_approval=False,
    )


@router.get("/{model_id}/approvals", response_model=list[ApprovalResponse])
async def list_approvals(
    model_id: UUID,
    current_user: CurrentUser,
    db: DB,
    status_filter: Optional[str] = None,
):
    """List pending approvals for a model."""
    model = db.query(Model).filter(
        Model.id == model_id,
        Model.deleted_at.is_(None),
    ).first()

    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Model not found",
        )

    # Check access
    project = db.query(Project).filter(Project.id == model.project_id).first()
    membership = db.query(Membership).filter(
        Membership.user_id == current_user.id,
        Membership.organization_id == project.organization_id,
    ).first()

    if not membership and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    query = (
        db.query(ModelApproval)
        .join(ModelVersion)
        .filter(ModelVersion.model_id == model_id)
    )

    if status_filter:
        try:
            approval_status = ApprovalStatus(status_filter)
            query = query.filter(ModelApproval.status == approval_status)
        except ValueError:
            pass

    approvals = query.order_by(ModelApproval.created_at.desc()).all()

    return [
        ApprovalResponse(
            id=a.id,
            model_version_id=a.model_version_id,
            status=a.status.value,
            requested_stage=a.requested_stage.value,
            comment=a.comment,
            requested_by_id=a.requested_by_id,
            reviewed_by_id=a.reviewed_by_id,
            reviewed_at=a.reviewed_at,
            created_at=a.created_at,
        )
        for a in approvals
    ]


@router.post("/approvals/{approval_id}/decision", response_model=ApprovalResponse)
async def decide_approval(
    approval_id: UUID,
    decision: ApprovalDecision,
    current_user: CurrentUser,
    db: DB,
):
    """Approve or reject a stage transition request."""
    approval = db.query(ModelApproval).filter(
        ModelApproval.id == approval_id,
    ).first()

    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Approval request not found",
        )

    if approval.status != ApprovalStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Approval already processed",
        )

    # Check admin permission
    model_version = db.query(ModelVersion).filter(ModelVersion.id == approval.model_version_id).first()
    model = db.query(Model).filter(Model.id == model_version.model_id).first()
    project = db.query(Project).filter(Project.id == model.project_id).first()

    membership = db.query(Membership).filter(
        Membership.user_id == current_user.id,
        Membership.organization_id == project.organization_id,
    ).first()

    if not membership or membership.role not in [RoleType.ADMIN, RoleType.OWNER]:
        if not current_user.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin role required to approve",
            )

    approval.status = ApprovalStatus(decision.status)
    approval.reviewed_by_id = current_user.id
    approval.reviewed_at = datetime.now(timezone.utc)
    if decision.comment:
        approval.comment = (approval.comment or "") + f"\n[Review]: {decision.comment}"

    # If approved, perform the stage transition
    if approval.status == ApprovalStatus.APPROVED:
        # Demote existing version in that stage
        if approval.requested_stage in [ModelStage.STAGING, ModelStage.PRODUCTION]:
            existing_in_stage = db.query(ModelVersion).filter(
                ModelVersion.model_id == model.id,
                ModelVersion.stage == approval.requested_stage,
                ModelVersion.id != model_version.id,
            ).all()
            for v in existing_in_stage:
                v.stage = ModelStage.ARCHIVED if approval.requested_stage == ModelStage.PRODUCTION else ModelStage.NONE

        model_version.stage = approval.requested_stage

    db.commit()
    db.refresh(approval)

    return ApprovalResponse(
        id=approval.id,
        model_version_id=approval.model_version_id,
        status=approval.status.value,
        requested_stage=approval.requested_stage.value,
        comment=approval.comment,
        requested_by_id=approval.requested_by_id,
        reviewed_by_id=approval.reviewed_by_id,
        reviewed_at=approval.reviewed_at,
        created_at=approval.created_at,
    )
