"""Metrics endpoints for retrieving run metrics."""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, status, Query

from app.api.v1.deps import DB, CurrentUser
from app.models.user import Membership
from app.models.project import Project
from app.models.run import Run, Metric
from app.schemas.run import MetricResponse, MetricSeries

router = APIRouter()


@router.get("/{run_id}", response_model=list[str])
async def get_metric_keys(
    run_id: UUID,
    current_user: CurrentUser,
    db: DB,
):
    """Get all metric keys for a run."""
    run = db.query(Run).filter(
        Run.id == run_id,
        Run.deleted_at.is_(None),
    ).first()

    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Run not found",
        )

    # Check access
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

    keys = (
        db.query(Metric.key)
        .filter(Metric.run_id == run_id)
        .distinct()
        .all()
    )

    return [k[0] for k in keys]


@router.get("/{run_id}/{metric_key}", response_model=MetricSeries)
async def get_metric_series(
    run_id: UUID,
    metric_key: str,
    current_user: CurrentUser,
    db: DB,
    start_step: Optional[int] = None,
    end_step: Optional[int] = None,
    sample: Optional[int] = Query(None, ge=10, le=10000),
):
    """Get time series data for a specific metric."""
    run = db.query(Run).filter(
        Run.id == run_id,
        Run.deleted_at.is_(None),
    ).first()

    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Run not found",
        )

    # Check access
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

    query = db.query(Metric).filter(
        Metric.run_id == run_id,
        Metric.key == metric_key,
    )

    if start_step is not None:
        query = query.filter(Metric.step >= start_step)
    if end_step is not None:
        query = query.filter(Metric.step <= end_step)

    metrics = query.order_by(Metric.step).all()

    if not metrics:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No metrics found for key '{metric_key}'",
        )

    # Optional downsampling for large series
    if sample and len(metrics) > sample:
        step_size = len(metrics) // sample
        metrics = metrics[::step_size][:sample]

    return MetricSeries(
        key=metric_key,
        values=[m.value for m in metrics],
        steps=[m.step for m in metrics],
        timestamps=[m.timestamp for m in metrics],
    )


@router.get("/{run_id}/summary", response_model=dict)
async def get_metrics_summary(
    run_id: UUID,
    current_user: CurrentUser,
    db: DB,
):
    """Get summary statistics for all metrics in a run."""
    run = db.query(Run).filter(
        Run.id == run_id,
        Run.deleted_at.is_(None),
    ).first()

    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Run not found",
        )

    # Check access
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

    # Get distinct keys
    keys = (
        db.query(Metric.key)
        .filter(Metric.run_id == run_id)
        .distinct()
        .all()
    )

    summary = {}
    for (key,) in keys:
        from sqlalchemy import func

        stats = (
            db.query(
                func.min(Metric.value).label("min"),
                func.max(Metric.value).label("max"),
                func.avg(Metric.value).label("avg"),
                func.count(Metric.value).label("count"),
            )
            .filter(Metric.run_id == run_id, Metric.key == key)
            .first()
        )

        # Get last value
        last = (
            db.query(Metric.value)
            .filter(Metric.run_id == run_id, Metric.key == key)
            .order_by(Metric.step.desc())
            .first()
        )

        summary[key] = {
            "min": stats.min,
            "max": stats.max,
            "avg": float(stats.avg) if stats.avg else None,
            "count": stats.count,
            "last": last[0] if last else None,
        }

    return summary
