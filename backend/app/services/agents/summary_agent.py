"""Summary Agent for generating project reports."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session
from sqlalchemy import func

from app.services.agents.base import BaseAgent
from app.models.run import Run, RunStatus, Metric
from app.models.project import Project
from app.models.artifact import Artifact, ArtifactVersion
from app.core.logging import get_logger

logger = get_logger(__name__)


class SummaryAgent(BaseAgent):
    """Agent that generates project summary reports."""

    @property
    def name(self) -> str:
        return "summary_agent"

    @property
    def system_prompt(self) -> str:
        return """You are an AI assistant that generates clear, insightful summary reports for ML experiment tracking.

Your reports should include:
1. Executive Summary - Key highlights and takeaways
2. Run Statistics - Total runs, success/failure rates, trends
3. Metrics Analysis - Best performing runs, metric improvements
4. Artifact Updates - New models, datasets created
5. Recommendations - Suggested next steps based on results

Guidelines:
- Be data-driven: cite specific numbers and run IDs
- Highlight both successes and failures
- Note any concerning trends (regressions, failures)
- Keep the report concise but comprehensive
- Format for readability with sections and bullet points"""

    def __init__(
        self,
        db: Session,
        project_id: UUID,
        start_time: datetime,
        end_time: datetime,
        output_format: str = "json",
        agent_run_id: Optional[UUID] = None,
    ):
        super().__init__(db, agent_run_id)
        self.project_id = project_id
        self.start_time = start_time
        self.end_time = end_time
        self.output_format = output_format

    async def _execute(self, input_data: dict) -> dict:
        # Gather statistics
        stats = await self._gather_statistics()

        # Generate summary using Claude
        messages = [
            {
                "role": "user",
                "content": f"""Generate a project summary report based on the following data:

Project Statistics for {self.start_time.date()} to {self.end_time.date()}:
{stats}

Please provide a comprehensive summary report.""",
            }
        ]

        response = self._call_claude(messages)

        # Extract the summary text
        summary_text = ""
        for block in response.content:
            if hasattr(block, "text"):
                summary_text += block.text

        result = {
            "summary": summary_text,
            "statistics": stats,
            "period": {
                "start": self.start_time.isoformat(),
                "end": self.end_time.isoformat(),
            },
        }

        # Generate HTML/PDF if requested
        if self.output_format == "html":
            result["html"] = self._generate_html(summary_text, stats)
        elif self.output_format == "pdf":
            # PDF generation would require WeasyPrint
            result["html"] = self._generate_html(summary_text, stats)
            # TODO: Convert HTML to PDF

        return result

    async def _gather_statistics(self) -> dict:
        """Gather project statistics for the time period."""
        # Run statistics
        runs_query = self.db.query(Run).filter(
            Run.project_id == self.project_id,
            Run.deleted_at.is_(None),
            Run.created_at >= self.start_time,
            Run.created_at <= self.end_time,
        )

        total_runs = runs_query.count()
        completed_runs = runs_query.filter(Run.status == RunStatus.COMPLETED).count()
        failed_runs = runs_query.filter(Run.status == RunStatus.FAILED).count()
        running_runs = runs_query.filter(Run.status == RunStatus.RUNNING).count()

        # Get recent runs with their summaries
        recent_runs = runs_query.order_by(Run.created_at.desc()).limit(10).all()

        # Metric statistics
        metric_stats = {}
        if recent_runs:
            run_ids = [r.id for r in recent_runs]

            # Get distinct metric keys
            metric_keys = (
                self.db.query(Metric.key)
                .filter(Metric.run_id.in_(run_ids))
                .distinct()
                .all()
            )

            for (key,) in metric_keys[:10]:  # Top 10 metrics
                # Get latest value for each run
                values = []
                for run in recent_runs:
                    latest = (
                        self.db.query(Metric.value)
                        .filter(Metric.run_id == run.id, Metric.key == key)
                        .order_by(Metric.step.desc())
                        .first()
                    )
                    if latest:
                        values.append({"run_id": run.run_id, "value": latest[0]})

                if values:
                    all_values = [v["value"] for v in values]
                    metric_stats[key] = {
                        "min": min(all_values),
                        "max": max(all_values),
                        "avg": sum(all_values) / len(all_values),
                        "best_run": max(values, key=lambda x: x["value"])["run_id"],
                    }

        # Artifact statistics
        new_artifacts = self.db.query(ArtifactVersion).join(Artifact).filter(
            Artifact.project_id == self.project_id,
            ArtifactVersion.created_at >= self.start_time,
            ArtifactVersion.created_at <= self.end_time,
        ).count()

        return {
            "runs": {
                "total": total_runs,
                "completed": completed_runs,
                "failed": failed_runs,
                "running": running_runs,
                "success_rate": f"{(completed_runs / total_runs * 100):.1f}%" if total_runs > 0 else "N/A",
            },
            "recent_runs": [
                {
                    "run_id": r.run_id,
                    "name": r.name,
                    "status": r.status.value,
                    "summary": r.summary,
                }
                for r in recent_runs[:5]
            ],
            "metrics": metric_stats,
            "artifacts": {
                "new_versions": new_artifacts,
            },
        }

    def _generate_html(self, summary_text: str, stats: dict) -> str:
        """Generate HTML report."""
        import markdown

        html_summary = markdown.markdown(summary_text)

        return f"""
<!DOCTYPE html>
<html>
<head>
    <title>Project Summary Report</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            max-width: 800px;
            margin: 0 auto;
            padding: 20px;
            line-height: 1.6;
        }}
        h1 {{ color: #1a1a2e; }}
        h2 {{ color: #16213e; border-bottom: 2px solid #e94560; padding-bottom: 5px; }}
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 15px;
            margin: 20px 0;
        }}
        .stat-box {{
            background: #f8f9fa;
            padding: 15px;
            border-radius: 8px;
            text-align: center;
        }}
        .stat-value {{
            font-size: 24px;
            font-weight: bold;
            color: #1a1a2e;
        }}
        .stat-label {{
            font-size: 12px;
            color: #666;
            text-transform: uppercase;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 15px 0;
        }}
        th, td {{
            padding: 10px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }}
        th {{ background: #f8f9fa; }}
        .success {{ color: #28a745; }}
        .failure {{ color: #dc3545; }}
    </style>
</head>
<body>
    <h1>📊 Project Summary Report</h1>
    <p><em>{stats.get('period', {}).get('start', 'N/A')} to {stats.get('period', {}).get('end', 'N/A')}</em></p>

    <div class="stats-grid">
        <div class="stat-box">
            <div class="stat-value">{stats['runs']['total']}</div>
            <div class="stat-label">Total Runs</div>
        </div>
        <div class="stat-box">
            <div class="stat-value success">{stats['runs']['completed']}</div>
            <div class="stat-label">Completed</div>
        </div>
        <div class="stat-box">
            <div class="stat-value failure">{stats['runs']['failed']}</div>
            <div class="stat-label">Failed</div>
        </div>
        <div class="stat-box">
            <div class="stat-value">{stats['runs']['success_rate']}</div>
            <div class="stat-label">Success Rate</div>
        </div>
    </div>

    <h2>Summary</h2>
    {html_summary}

    <h2>Recent Runs</h2>
    <table>
        <tr>
            <th>Run ID</th>
            <th>Name</th>
            <th>Status</th>
        </tr>
        {''.join(f"<tr><td>{r['run_id']}</td><td>{r['name'] or 'Unnamed'}</td><td>{r['status']}</td></tr>" for r in stats.get('recent_runs', []))}
    </table>

    <footer style="margin-top: 40px; color: #666; font-size: 12px;">
        Generated by EurW&B Summary Agent • {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
    </footer>
</body>
</html>
"""


async def generate_project_summary(
    project_id: UUID,
    start_time: datetime,
    end_time: datetime,
    output_format: str,
    db: Session,
    agent_run_id: Optional[UUID] = None,
) -> dict:
    """Generate a project summary report."""
    agent = SummaryAgent(
        db=db,
        project_id=project_id,
        start_time=start_time,
        end_time=end_time,
        output_format=output_format,
        agent_run_id=agent_run_id,
    )
    return await agent.run({})
