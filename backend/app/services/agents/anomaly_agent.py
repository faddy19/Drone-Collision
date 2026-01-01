"""Anomaly Detection Agent for identifying metric drift and outliers."""

from typing import Optional
from uuid import UUID
import statistics

from sqlalchemy.orm import Session

from app.services.agents.base import BaseAgent
from app.models.run import Run, RunStatus, Metric
from app.models.project import Project
from app.core.logging import get_logger

logger = get_logger(__name__)


class AnomalyAgent(BaseAgent):
    """Agent that detects anomalies in run metrics."""

    @property
    def name(self) -> str:
        return "anomaly_agent"

    @property
    def system_prompt(self) -> str:
        return """You are an AI assistant specialized in detecting anomalies in ML experiment metrics.

Your role is to:
1. Analyze metric data across runs to identify outliers
2. Detect significant regressions or improvements
3. Flag suspicious patterns (stuck metrics, sudden spikes, NaN values)
4. Provide clear explanations of what was detected and why it matters

When reporting anomalies:
- Always cite specific run IDs and metric values
- Explain the statistical basis for flagging (e.g., "3 std devs from mean")
- Prioritize by severity (critical, warning, info)
- Suggest possible causes when applicable

Be precise and data-driven. Only flag genuine anomalies, not normal variation."""

    def __init__(
        self,
        db: Session,
        project_id: UUID,
        metric_keys: Optional[list[str]] = None,
        lookback_runs: int = 10,
        agent_run_id: Optional[UUID] = None,
    ):
        super().__init__(db, agent_run_id)
        self.project_id = project_id
        self.metric_keys = metric_keys
        self.lookback_runs = lookback_runs

    async def _execute(self, input_data: dict) -> dict:
        # Gather metric data
        anomalies = await self._detect_anomalies()

        if not anomalies["detected"]:
            return {
                "has_anomalies": False,
                "message": "No anomalies detected in recent runs",
                "anomalies": [],
                "runs_analyzed": anomalies["runs_analyzed"],
            }

        # Use Claude to generate explanations
        messages = [
            {
                "role": "user",
                "content": f"""Analyze these detected anomalies and provide a summary:

Anomalies detected:
{anomalies['detected']}

Metric statistics:
{anomalies['statistics']}

Please provide:
1. A summary of the most significant findings
2. Severity assessment for each anomaly
3. Possible causes or areas to investigate""",
            }
        ]

        response = self._call_claude(messages)

        explanation = ""
        for block in response.content:
            if hasattr(block, "text"):
                explanation += block.text

        return {
            "has_anomalies": True,
            "explanation": explanation,
            "anomalies": anomalies["detected"],
            "statistics": anomalies["statistics"],
            "runs_analyzed": anomalies["runs_analyzed"],
        }

    async def _detect_anomalies(self) -> dict:
        """Detect anomalies using statistical methods."""
        # Get recent completed runs
        runs = (
            self.db.query(Run)
            .filter(
                Run.project_id == self.project_id,
                Run.deleted_at.is_(None),
                Run.status == RunStatus.COMPLETED,
            )
            .order_by(Run.created_at.desc())
            .limit(self.lookback_runs)
            .all()
        )

        if len(runs) < 3:
            return {
                "detected": [],
                "statistics": {},
                "runs_analyzed": len(runs),
            }

        run_ids = [r.id for r in runs]

        # Get metric keys to analyze
        if self.metric_keys:
            keys_to_analyze = self.metric_keys
        else:
            # Get all distinct keys
            keys = (
                self.db.query(Metric.key)
                .filter(Metric.run_id.in_(run_ids))
                .distinct()
                .all()
            )
            keys_to_analyze = [k[0] for k in keys][:20]  # Limit to 20 metrics

        anomalies = []
        statistics_data = {}

        for key in keys_to_analyze:
            # Get final value for each run
            values_by_run = {}
            for run in runs:
                latest = (
                    self.db.query(Metric.value)
                    .filter(Metric.run_id == run.id, Metric.key == key)
                    .order_by(Metric.step.desc())
                    .first()
                )
                if latest:
                    values_by_run[run.run_id] = latest[0]

            if len(values_by_run) < 3:
                continue

            values = list(values_by_run.values())

            # Calculate statistics
            try:
                mean = statistics.mean(values)
                stdev = statistics.stdev(values) if len(values) > 1 else 0
                median = statistics.median(values)
            except statistics.StatisticsError:
                continue

            statistics_data[key] = {
                "mean": mean,
                "stdev": stdev,
                "median": median,
                "min": min(values),
                "max": max(values),
                "n": len(values),
            }

            # Detect outliers using Z-score (> 2 std devs)
            if stdev > 0:
                for run_id, value in values_by_run.items():
                    z_score = abs(value - mean) / stdev
                    if z_score > 2:
                        severity = "critical" if z_score > 3 else "warning"
                        direction = "above" if value > mean else "below"
                        anomalies.append({
                            "type": "outlier",
                            "severity": severity,
                            "metric": key,
                            "run_id": run_id,
                            "value": value,
                            "expected_range": f"{mean - 2*stdev:.4f} to {mean + 2*stdev:.4f}",
                            "z_score": round(z_score, 2),
                            "description": f"Value {value:.4f} is {z_score:.1f} std devs {direction} mean",
                        })

            # Detect trend changes (compare latest to baseline)
            if len(runs) >= 5:
                latest_run = runs[0]
                if latest_run.run_id in values_by_run:
                    latest_value = values_by_run[latest_run.run_id]
                    baseline_values = [v for rid, v in values_by_run.items() if rid != latest_run.run_id]

                    if baseline_values:
                        baseline_mean = statistics.mean(baseline_values)
                        baseline_stdev = statistics.stdev(baseline_values) if len(baseline_values) > 1 else 0

                        if baseline_stdev > 0:
                            change = (latest_value - baseline_mean) / baseline_mean * 100 if baseline_mean != 0 else 0

                            # Flag significant changes (> 20%)
                            if abs(change) > 20:
                                direction = "improved" if change > 0 else "regressed"
                                anomalies.append({
                                    "type": "trend_change",
                                    "severity": "info" if change > 0 else "warning",
                                    "metric": key,
                                    "run_id": latest_run.run_id,
                                    "value": latest_value,
                                    "baseline_mean": baseline_mean,
                                    "change_percent": round(change, 1),
                                    "description": f"Latest run {direction} by {abs(change):.1f}% from baseline",
                                })

        # Check for failed runs
        failed_runs = (
            self.db.query(Run)
            .filter(
                Run.project_id == self.project_id,
                Run.deleted_at.is_(None),
                Run.status == RunStatus.FAILED,
            )
            .order_by(Run.created_at.desc())
            .limit(5)
            .all()
        )

        if failed_runs:
            failed_rate = len(failed_runs) / (len(runs) + len(failed_runs)) * 100
            if failed_rate > 20:
                anomalies.append({
                    "type": "failure_spike",
                    "severity": "critical" if failed_rate > 50 else "warning",
                    "metric": "run_status",
                    "value": failed_rate,
                    "failed_runs": [r.run_id for r in failed_runs],
                    "description": f"{failed_rate:.1f}% of recent runs have failed",
                })

        return {
            "detected": anomalies,
            "statistics": statistics_data,
            "runs_analyzed": len(runs),
        }


async def detect_run_anomalies(
    project_id: UUID,
    metric_keys: Optional[list[str]],
    lookback_runs: int,
    db: Session,
    agent_run_id: Optional[UUID] = None,
) -> dict:
    """Detect anomalies in project runs."""
    agent = AnomalyAgent(
        db=db,
        project_id=project_id,
        metric_keys=metric_keys,
        lookback_runs=lookback_runs,
        agent_run_id=agent_run_id,
    )
    return await agent.run({})
