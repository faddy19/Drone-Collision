"""Agent endpoints for AI-powered features."""

from datetime import datetime, timezone, timedelta
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, status, Query, BackgroundTasks

from app.api.v1.deps import DB, CurrentUser
from app.models.user import Membership
from app.models.project import Project
from app.models.audit import AgentRun
from app.core.config import settings

router = APIRouter()


@router.post("/ask")
async def ask_question(
    question: str,
    project_id: UUID,
    current_user: CurrentUser,
    db: DB,
    background_tasks: BackgroundTasks,
):
    """Ask a natural language question about runs and experiments.

    Uses Claude to answer questions over run data, metrics, and artifacts.
    """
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

    membership = db.query(Membership).filter(
        Membership.user_id == current_user.id,
        Membership.organization_id == project.organization_id,
    ).first()

    if not membership and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    # Check if API key is configured
    if not settings.ANTHROPIC_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Agent features require ANTHROPIC_API_KEY configuration",
        )

    # Create agent run record
    agent_run = AgentRun(
        agent_name="qna_agent",
        status="running",
        input_data={"question": question, "project_id": str(project_id)},
        organization_id=project.organization_id,
        project_id=project_id,
        triggered_by_id=current_user.id,
    )
    db.add(agent_run)
    db.commit()
    db.refresh(agent_run)

    # Import and run the agent (synchronous for now, could be async)
    try:
        from app.services.agents.qna_agent import answer_question

        result = await answer_question(
            question=question,
            project_id=project_id,
            db=db,
            agent_run_id=agent_run.id,
        )

        agent_run.status = "completed"
        agent_run.finished_at = datetime.now(timezone.utc)
        agent_run.output_data = result
        db.commit()

        return {
            "answer": result.get("answer", ""),
            "sources": result.get("sources", []),
            "agent_run_id": str(agent_run.id),
        }

    except Exception as e:
        agent_run.status = "failed"
        agent_run.finished_at = datetime.now(timezone.utc)
        agent_run.error_message = str(e)
        db.commit()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Agent error: {str(e)}",
        )


@router.post("/summary")
async def generate_summary(
    project_id: UUID,
    current_user: CurrentUser,
    db: DB,
    timeframe: str = Query("week", regex="^(day|week|month)$"),
    format: str = Query("json", regex="^(json|html|pdf)$"),
):
    """Generate a project summary report.

    Summarizes runs, metrics trends, anomalies, and key insights.
    """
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

    membership = db.query(Membership).filter(
        Membership.user_id == current_user.id,
        Membership.organization_id == project.organization_id,
    ).first()

    if not membership and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    # Calculate time window
    now = datetime.now(timezone.utc)
    if timeframe == "day":
        start_time = now - timedelta(days=1)
    elif timeframe == "week":
        start_time = now - timedelta(weeks=1)
    else:  # month
        start_time = now - timedelta(days=30)

    # Create agent run record
    agent_run = AgentRun(
        agent_name="summary_agent",
        status="running",
        input_data={
            "project_id": str(project_id),
            "timeframe": timeframe,
            "format": format,
        },
        organization_id=project.organization_id,
        project_id=project_id,
        triggered_by_id=current_user.id,
    )
    db.add(agent_run)
    db.commit()
    db.refresh(agent_run)

    try:
        from app.services.agents.summary_agent import generate_project_summary

        result = await generate_project_summary(
            project_id=project_id,
            start_time=start_time,
            end_time=now,
            output_format=format,
            db=db,
            agent_run_id=agent_run.id,
        )

        agent_run.status = "completed"
        agent_run.finished_at = datetime.now(timezone.utc)
        agent_run.output_data = {"summary_generated": True}
        db.commit()

        return result

    except Exception as e:
        agent_run.status = "failed"
        agent_run.finished_at = datetime.now(timezone.utc)
        agent_run.error_message = str(e)
        db.commit()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Summary generation error: {str(e)}",
        )


@router.post("/detect-anomalies")
async def detect_anomalies(
    project_id: UUID,
    current_user: CurrentUser,
    db: DB,
    metric_keys: Optional[list[str]] = None,
    lookback_runs: int = Query(10, ge=2, le=100),
):
    """Detect anomalies in recent runs.

    Compares recent runs to historical baseline to identify outliers.
    """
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

    membership = db.query(Membership).filter(
        Membership.user_id == current_user.id,
        Membership.organization_id == project.organization_id,
    ).first()

    if not membership and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    # Create agent run record
    agent_run = AgentRun(
        agent_name="anomaly_agent",
        status="running",
        input_data={
            "project_id": str(project_id),
            "metric_keys": metric_keys,
            "lookback_runs": lookback_runs,
        },
        organization_id=project.organization_id,
        project_id=project_id,
        triggered_by_id=current_user.id,
    )
    db.add(agent_run)
    db.commit()
    db.refresh(agent_run)

    try:
        from app.services.agents.anomaly_agent import detect_run_anomalies

        result = await detect_run_anomalies(
            project_id=project_id,
            metric_keys=metric_keys,
            lookback_runs=lookback_runs,
            db=db,
            agent_run_id=agent_run.id,
        )

        agent_run.status = "completed"
        agent_run.finished_at = datetime.now(timezone.utc)
        agent_run.output_data = result
        db.commit()

        return result

    except Exception as e:
        agent_run.status = "failed"
        agent_run.finished_at = datetime.now(timezone.utc)
        agent_run.error_message = str(e)
        db.commit()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Anomaly detection error: {str(e)}",
        )


@router.get("/runs")
async def list_agent_runs(
    current_user: CurrentUser,
    db: DB,
    project_id: Optional[UUID] = None,
    agent_name: Optional[str] = None,
    status_filter: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """List agent execution history."""
    # Get accessible orgs
    memberships = db.query(Membership).filter(
        Membership.user_id == current_user.id
    ).all()
    org_ids = [m.organization_id for m in memberships]

    query = db.query(AgentRun).filter(
        AgentRun.organization_id.in_(org_ids)
    )

    if project_id:
        query = query.filter(AgentRun.project_id == project_id)

    if agent_name:
        query = query.filter(AgentRun.agent_name == agent_name)

    if status_filter:
        query = query.filter(AgentRun.status == status_filter)

    total = query.count()
    runs = (
        query.order_by(AgentRun.started_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    results = []
    for run in runs:
        results.append({
            "id": str(run.id),
            "agent_name": run.agent_name,
            "status": run.status,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "finished_at": run.finished_at.isoformat() if run.finished_at else None,
            "input_tokens": run.input_tokens,
            "output_tokens": run.output_tokens,
            "error_message": run.error_message,
        })

    return {
        "items": results,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/runs/{run_id}")
async def get_agent_run(
    run_id: UUID,
    current_user: CurrentUser,
    db: DB,
):
    """Get detailed agent run information for auditing."""
    agent_run = db.query(AgentRun).filter(AgentRun.id == run_id).first()

    if not agent_run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent run not found",
        )

    # Check access via organization
    membership = db.query(Membership).filter(
        Membership.user_id == current_user.id,
        Membership.organization_id == agent_run.organization_id,
    ).first()

    if not membership and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    return {
        "id": str(agent_run.id),
        "agent_name": agent_run.agent_name,
        "agent_version": agent_run.agent_version,
        "status": agent_run.status,
        "started_at": agent_run.started_at.isoformat() if agent_run.started_at else None,
        "finished_at": agent_run.finished_at.isoformat() if agent_run.finished_at else None,
        "input_data": agent_run.input_data,
        "output_data": agent_run.output_data,
        "tool_calls": agent_run.tool_calls,
        "prompts": agent_run.prompts,
        "responses": agent_run.responses,
        "input_tokens": agent_run.input_tokens,
        "output_tokens": agent_run.output_tokens,
        "error_message": agent_run.error_message,
        "error_traceback": agent_run.error_traceback,
    }
