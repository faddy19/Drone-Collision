"""Run management and ingestion endpoints."""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, status, Query

from app.api.v1.deps import DB, CurrentUser, OptionalUser
from app.models.user import Membership, Organization
from app.models.project import Project
from app.models.run import Run, RunStatus, Metric, RunTag
from app.schemas.run import (
    RunCreate,
    RunUpdate,
    RunResponse,
    RunDetail,
    RunIngest,
    RunIngestResponse,
    MetricBatchIngest,
    RunFinish,
    RunComparison,
    MetricSeries,
)
from app.schemas.common import PaginatedResponse

router = APIRouter()
ingest_router = APIRouter()


@router.get("", response_model=PaginatedResponse[RunResponse])
async def list_runs(
    project_id: UUID,
    current_user: CurrentUser,
    db: DB,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: Optional[str] = None,
    search: Optional[str] = None,
):
    """List runs in a project."""
    # Check access
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.deleted_at.is_(None),
    ).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )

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

    query = db.query(Run).filter(
        Run.project_id == project_id,
        Run.deleted_at.is_(None),
    )

    if status_filter:
        try:
            run_status = RunStatus(status_filter)
            query = query.filter(Run.status == run_status)
        except ValueError:
            pass

    if search:
        query = query.filter(
            Run.name.ilike(f"%{search}%") | Run.run_id.ilike(f"%{search}%")
        )

    total = query.count()
    runs = (
        query.order_by(Run.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    # Add tags to response
    result = []
    for run in runs:
        run_dict = run.__dict__.copy()
        run_dict["status"] = run.status.value
        run_dict["tags"] = [{"key": t.key, "value": t.value} for t in run.tags]
        result.append(RunResponse(**run_dict))

    return PaginatedResponse(
        items=result,
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size,
    )


@router.get("/{run_id}", response_model=RunDetail)
async def get_run(
    run_id: UUID,
    current_user: CurrentUser,
    db: DB,
):
    """Get run details with metric keys."""
    run = db.query(Run).filter(
        Run.id == run_id,
        Run.deleted_at.is_(None),
    ).first()

    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Run not found",
        )

    # Check access via project
    project = db.query(Project).filter(Project.id == run.project_id).first()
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

    # Get unique metric keys
    metric_keys = (
        db.query(Metric.key)
        .filter(Metric.run_id == run_id)
        .distinct()
        .all()
    )

    # Get artifact count
    from app.models.artifact import ArtifactVersion
    artifact_count = (
        db.query(ArtifactVersion)
        .filter(ArtifactVersion.source_run_id == run_id)
        .count()
    )

    run_dict = run.__dict__.copy()
    run_dict["status"] = run.status.value
    run_dict["tags"] = [{"key": t.key, "value": t.value} for t in run.tags]
    run_dict["metrics_keys"] = [k[0] for k in metric_keys]
    run_dict["artifact_count"] = artifact_count

    return RunDetail(**run_dict)


@router.patch("/{run_id}", response_model=RunResponse)
async def update_run(
    run_id: UUID,
    update: RunUpdate,
    current_user: CurrentUser,
    db: DB,
):
    """Update run metadata."""
    run = db.query(Run).filter(
        Run.id == run_id,
        Run.deleted_at.is_(None),
    ).first()

    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Run not found",
        )

    # Check write access
    project = db.query(Project).filter(Project.id == run.project_id).first()
    from app.models.user import RoleType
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
        run.name = update.name
    if update.notes is not None:
        run.notes = update.notes
    if update.status is not None:
        try:
            run.status = RunStatus(update.status)
        except ValueError:
            pass

    if update.tags is not None:
        # Replace tags
        db.query(RunTag).filter(RunTag.run_id == run_id).delete()
        for tag in update.tags:
            db.add(RunTag(run_id=run_id, key=tag["key"], value=tag.get("value")))

    db.commit()
    db.refresh(run)

    run_dict = run.__dict__.copy()
    run_dict["status"] = run.status.value
    run_dict["tags"] = [{"key": t.key, "value": t.value} for t in run.tags]
    return RunResponse(**run_dict)


@router.delete("/{run_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_run(
    run_id: UUID,
    current_user: CurrentUser,
    db: DB,
):
    """Delete a run."""
    run = db.query(Run).filter(
        Run.id == run_id,
        Run.deleted_at.is_(None),
    ).first()

    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Run not found",
        )

    # Check write access
    project = db.query(Project).filter(Project.id == run.project_id).first()
    from app.models.user import RoleType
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

    run.deleted_at = datetime.now(timezone.utc)
    db.commit()


@router.post("/compare", response_model=dict)
async def compare_runs(
    comparison: RunComparison,
    current_user: CurrentUser,
    db: DB,
):
    """Compare multiple runs side by side."""
    runs = db.query(Run).filter(
        Run.id.in_(comparison.run_ids),
        Run.deleted_at.is_(None),
    ).all()

    if len(runs) != len(comparison.run_ids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more runs not found",
        )

    # Verify all runs are from same project and user has access
    project_ids = set(r.project_id for r in runs)
    if len(project_ids) > 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="All runs must be from the same project",
        )

    project_id = list(project_ids)[0]
    project = db.query(Project).filter(Project.id == project_id).first()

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

    # Get metrics for comparison
    result = {"runs": [], "metrics": {}}

    for run in runs:
        run_data = {
            "id": str(run.id),
            "run_id": run.run_id,
            "name": run.name,
            "status": run.status.value,
            "config": run.config,
            "summary": run.summary,
            "created_at": run.created_at.isoformat(),
        }
        result["runs"].append(run_data)

    # Get all metric keys or filtered ones
    if comparison.metric_keys:
        metric_keys = comparison.metric_keys
    else:
        metric_keys_query = (
            db.query(Metric.key)
            .filter(Metric.run_id.in_(comparison.run_ids))
            .distinct()
            .all()
        )
        metric_keys = [k[0] for k in metric_keys_query]

    for key in metric_keys:
        result["metrics"][key] = {}
        for run in runs:
            metrics = (
                db.query(Metric)
                .filter(Metric.run_id == run.id, Metric.key == key)
                .order_by(Metric.step)
                .all()
            )
            result["metrics"][key][str(run.id)] = {
                "values": [m.value for m in metrics],
                "steps": [m.step for m in metrics],
            }

    return result


# Ingestion endpoints (for SDK)
@ingest_router.post("/run", response_model=RunIngestResponse)
async def ingest_run(
    data: RunIngest,
    db: DB,
    current_user: OptionalUser = None,
):
    """Initialize a new run from SDK."""
    # Parse project identifier (org/project or just project)
    if "/" in data.project:
        org_slug, project_slug = data.project.split("/", 1)
        org = db.query(Organization).filter(
            Organization.slug == org_slug,
            Organization.deleted_at.is_(None),
        ).first()
        if not org:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Organization '{org_slug}' not found",
            )

        project = db.query(Project).filter(
            Project.organization_id == org.id,
            Project.slug == project_slug,
            Project.deleted_at.is_(None),
        ).first()
    else:
        # Assume first org the user belongs to, or first public project
        project = db.query(Project).filter(
            Project.slug == data.project,
            Project.deleted_at.is_(None),
        ).first()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project '{data.project}' not found",
        )

    # Generate run_id if not provided
    run_id = data.run_id or f"run-{uuid4().hex[:8]}"

    # Check for duplicate run_id in project
    existing = db.query(Run).filter(
        Run.project_id == project.id,
        Run.run_id == run_id,
    ).first()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Run ID '{run_id}' already exists in project",
        )

    # Create run
    run = Run(
        project_id=project.id,
        run_id=run_id,
        name=data.name,
        status=RunStatus.RUNNING,
        config=data.config,
        notes=data.notes,
        started_at=datetime.now(timezone.utc),
        git_commit=data.git_commit,
        git_branch=data.git_branch,
        git_repo=data.git_repo,
        host=data.host,
        username=data.username,
        user_id=current_user.id if current_user else None,
    )
    db.add(run)

    # Add tags
    for tag in data.tags:
        db.add(RunTag(run_id=run.id, key=tag["key"], value=tag.get("value")))

    # Update project run count
    project.run_count += 1

    db.commit()
    db.refresh(run)

    return RunIngestResponse(
        run_id=run.run_id,
        run_uuid=run.id,
        project_id=project.id,
        status="running",
    )


@ingest_router.post("/metrics")
async def ingest_metrics(
    data: MetricBatchIngest,
    db: DB,
):
    """Batch ingest metrics for a run."""
    # Find run by run_id
    run = db.query(Run).filter(Run.run_id == data.run_id).first()

    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Run '{data.run_id}' not found",
        )

    if run.status not in [RunStatus.RUNNING, RunStatus.PENDING]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot log metrics to a finished run",
        )

    # Update heartbeat
    run.heartbeat_at = datetime.now(timezone.utc)

    # Add metrics
    for metric in data.metrics:
        db.add(Metric(
            run_id=run.id,
            key=metric.key,
            value=metric.value,
            step=metric.step,
            timestamp=metric.timestamp or datetime.now(timezone.utc),
            epoch=metric.epoch,
        ))

        # Update summary with latest value
        run.summary[metric.key] = metric.value

    db.commit()

    return {"status": "ok", "count": len(data.metrics)}


@ingest_router.post("/finish")
async def finish_run(
    data: RunFinish,
    db: DB,
):
    """Mark a run as finished."""
    run = db.query(Run).filter(Run.run_id == data.run_id).first()

    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Run '{data.run_id}' not found",
        )

    try:
        run.status = RunStatus(data.status)
    except ValueError:
        run.status = RunStatus.COMPLETED

    run.finished_at = datetime.now(timezone.utc)

    # Merge summary
    if data.summary:
        run.summary = {**run.summary, **data.summary}

    db.commit()

    return {"status": "ok", "run_id": run.run_id, "final_status": run.status.value}
