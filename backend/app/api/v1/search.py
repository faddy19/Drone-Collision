"""Search endpoints."""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, status, Query

from app.api.v1.deps import DB, CurrentUser
from app.models.user import Membership
from app.models.project import Project
from app.models.run import Run, Metric
from app.models.artifact import Artifact

router = APIRouter()


@router.get("/runs")
async def search_runs(
    current_user: CurrentUser,
    db: DB,
    q: str = Query(..., min_length=1),
    project_id: Optional[UUID] = None,
    org_id: Optional[UUID] = None,
    limit: int = Query(20, ge=1, le=100),
):
    """Search runs by name, run_id, or notes."""
    # Get accessible project IDs
    memberships = db.query(Membership).filter(
        Membership.user_id == current_user.id
    ).all()
    org_ids = [m.organization_id for m in memberships]

    if org_id:
        if org_id not in org_ids and not current_user.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not a member of this organization",
            )
        org_ids = [org_id]

    # Build project filter
    project_query = db.query(Project.id).filter(
        Project.organization_id.in_(org_ids),
        Project.deleted_at.is_(None),
    )

    if project_id:
        project_query = project_query.filter(Project.id == project_id)

    project_ids = [p[0] for p in project_query.all()]

    if not project_ids:
        return {"results": [], "total": 0}

    # Search runs
    search_term = f"%{q}%"
    query = db.query(Run).filter(
        Run.project_id.in_(project_ids),
        Run.deleted_at.is_(None),
        (
            Run.name.ilike(search_term) |
            Run.run_id.ilike(search_term) |
            Run.notes.ilike(search_term)
        ),
    )

    total = query.count()
    runs = query.order_by(Run.created_at.desc()).limit(limit).all()

    results = []
    for run in runs:
        results.append({
            "id": str(run.id),
            "run_id": run.run_id,
            "name": run.name,
            "project_id": str(run.project_id),
            "status": run.status.value,
            "created_at": run.created_at.isoformat(),
            "type": "run",
        })

    return {"results": results, "total": total}


@router.get("/artifacts")
async def search_artifacts(
    current_user: CurrentUser,
    db: DB,
    q: str = Query(..., min_length=1),
    project_id: Optional[UUID] = None,
    org_id: Optional[UUID] = None,
    artifact_type: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
):
    """Search artifacts by name or description."""
    # Get accessible project IDs (same as above)
    memberships = db.query(Membership).filter(
        Membership.user_id == current_user.id
    ).all()
    org_ids = [m.organization_id for m in memberships]

    if org_id:
        if org_id not in org_ids and not current_user.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not a member of this organization",
            )
        org_ids = [org_id]

    project_query = db.query(Project.id).filter(
        Project.organization_id.in_(org_ids),
        Project.deleted_at.is_(None),
    )

    if project_id:
        project_query = project_query.filter(Project.id == project_id)

    project_ids = [p[0] for p in project_query.all()]

    if not project_ids:
        return {"results": [], "total": 0}

    # Search artifacts
    search_term = f"%{q}%"
    query = db.query(Artifact).filter(
        Artifact.project_id.in_(project_ids),
        Artifact.deleted_at.is_(None),
        (
            Artifact.name.ilike(search_term) |
            Artifact.description.ilike(search_term)
        ),
    )

    if artifact_type:
        query = query.filter(Artifact.type == artifact_type)

    total = query.count()
    artifacts = query.order_by(Artifact.updated_at.desc()).limit(limit).all()

    results = []
    for artifact in artifacts:
        results.append({
            "id": str(artifact.id),
            "name": artifact.name,
            "type": artifact.type,
            "project_id": str(artifact.project_id),
            "latest_version": artifact.latest_version,
            "created_at": artifact.created_at.isoformat(),
            "result_type": "artifact",
        })

    return {"results": results, "total": total}


@router.get("/global")
async def global_search(
    current_user: CurrentUser,
    db: DB,
    q: str = Query(..., min_length=1),
    org_id: Optional[UUID] = None,
    limit: int = Query(20, ge=1, le=100),
):
    """Global search across runs, artifacts, and models."""
    # Get accessible orgs
    memberships = db.query(Membership).filter(
        Membership.user_id == current_user.id
    ).all()
    org_ids = [m.organization_id for m in memberships]

    if org_id:
        if org_id not in org_ids and not current_user.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not a member of this organization",
            )
        org_ids = [org_id]

    project_ids = [
        p[0] for p in db.query(Project.id)
        .filter(Project.organization_id.in_(org_ids), Project.deleted_at.is_(None))
        .all()
    ]

    if not project_ids:
        return {"results": [], "total": 0}

    search_term = f"%{q}%"
    per_type_limit = limit // 3

    results = []

    # Search runs
    runs = (
        db.query(Run)
        .filter(
            Run.project_id.in_(project_ids),
            Run.deleted_at.is_(None),
            Run.name.ilike(search_term) | Run.run_id.ilike(search_term),
        )
        .order_by(Run.created_at.desc())
        .limit(per_type_limit)
        .all()
    )

    for run in runs:
        results.append({
            "id": str(run.id),
            "name": run.name or run.run_id,
            "project_id": str(run.project_id),
            "type": "run",
            "subtitle": f"Status: {run.status.value}",
        })

    # Search artifacts
    artifacts = (
        db.query(Artifact)
        .filter(
            Artifact.project_id.in_(project_ids),
            Artifact.deleted_at.is_(None),
            Artifact.name.ilike(search_term),
        )
        .order_by(Artifact.updated_at.desc())
        .limit(per_type_limit)
        .all()
    )

    for artifact in artifacts:
        results.append({
            "id": str(artifact.id),
            "name": artifact.name,
            "project_id": str(artifact.project_id),
            "type": "artifact",
            "subtitle": f"Type: {artifact.type}, v{artifact.latest_version}",
        })

    # Search models
    from app.models.model_registry import Model

    models = (
        db.query(Model)
        .filter(
            Model.project_id.in_(project_ids),
            Model.deleted_at.is_(None),
            Model.name.ilike(search_term),
        )
        .order_by(Model.updated_at.desc())
        .limit(per_type_limit)
        .all()
    )

    for model in models:
        results.append({
            "id": str(model.id),
            "name": model.name,
            "project_id": str(model.project_id),
            "type": "model",
            "subtitle": model.description or "Registered model",
        })

    return {
        "results": results,
        "total": len(results),
        "query": q,
    }
