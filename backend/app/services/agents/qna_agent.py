"""Q&A Agent for answering questions about runs and experiments."""

from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session
from sqlalchemy import text

from app.services.agents.base import BaseAgent, AGENT_TOOLS
from app.models.run import Run, Metric
from app.models.project import Project
from app.models.artifact import Artifact
from app.core.logging import get_logger

logger = get_logger(__name__)


class QnAAgent(BaseAgent):
    """Agent that answers questions about runs and experiments."""

    @property
    def name(self) -> str:
        return "qna_agent"

    @property
    def system_prompt(self) -> str:
        return """You are an AI assistant for EurW&B, an MLOps experiment tracking platform.
Your role is to help users understand their experiment data by answering questions about:
- Runs and their configurations
- Metrics and training progress
- Artifacts and model versions
- Comparisons between runs

Guidelines:
1. Always cite specific run IDs and artifact versions in your answers
2. Use the provided tools to fetch actual data - don't make up information
3. When comparing runs, highlight key differences in config and metrics
4. If you can't find the information, say so clearly
5. Keep responses concise but informative
6. Format numbers and metrics clearly

You have access to tools to query the database and fetch run/artifact information.
Always verify your information before responding."""

    @property
    def tools(self) -> list[dict]:
        return [
            AGENT_TOOLS["db_query"],
            AGENT_TOOLS["fetch_run"],
            AGENT_TOOLS["list_runs"],
            AGENT_TOOLS["get_metrics"],
            AGENT_TOOLS["list_artifacts"],
        ]

    def __init__(self, db: Session, project_id: UUID, agent_run_id: Optional[UUID] = None):
        super().__init__(db, agent_run_id)
        self.project_id = project_id

    async def _execute(self, input_data: dict) -> dict:
        question = input_data.get("question", "")

        # Build context about the project
        project = self.db.query(Project).filter(Project.id == self.project_id).first()

        context = f"""
Project: {project.name} (ID: {self.project_id})
Description: {project.description or 'No description'}
Total runs: {project.run_count}
Total artifacts: {project.artifact_count}
"""

        messages = [
            {
                "role": "user",
                "content": f"""Context about the current project:
{context}

User question: {question}

Please answer this question using the available tools to fetch relevant data.
Always cite run IDs and artifact versions in your answer.""",
            }
        ]

        sources = []
        max_iterations = 5

        for _ in range(max_iterations):
            response = self._call_claude(messages, tools=self.tools)

            # Check if we need to handle tool calls
            if response.stop_reason == "tool_use":
                tool_results = []
                for block in response.content:
                    if block.type == "tool_use":
                        tool_result = await self._handle_tool_call(
                            block.name,
                            block.input,
                            sources,
                        )
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": str(tool_result),
                        })

                # Add assistant message and tool results
                messages.append({"role": "assistant", "content": response.content})
                messages.append({"role": "user", "content": tool_results})

            else:
                # Extract final answer
                answer = ""
                for block in response.content:
                    if hasattr(block, "text"):
                        answer += block.text

                return {
                    "answer": answer,
                    "sources": sources,
                }

        return {
            "answer": "I was unable to fully answer your question within the allowed iterations.",
            "sources": sources,
        }

    async def _handle_tool_call(
        self,
        tool_name: str,
        tool_input: dict,
        sources: list,
    ) -> str:
        """Handle a tool call and return the result."""
        try:
            if tool_name == "db_query":
                result = await self._execute_query(tool_input["query"])
            elif tool_name == "fetch_run":
                result = await self._fetch_run(tool_input["run_id"])
                sources.append({"type": "run", "id": tool_input["run_id"]})
            elif tool_name == "list_runs":
                result = await self._list_runs(tool_input)
            elif tool_name == "get_metrics":
                result = await self._get_metrics(tool_input)
            elif tool_name == "list_artifacts":
                result = await self._list_artifacts(tool_input)
            else:
                result = f"Unknown tool: {tool_name}"

            self._record_tool_call(tool_name, tool_input, result)
            return result

        except Exception as e:
            logger.error(
                "tool_call_error",
                tool_name=tool_name,
                error=str(e),
            )
            return f"Error executing {tool_name}: {str(e)}"

    async def _execute_query(self, query: str) -> str:
        """Execute a read-only SQL query."""
        # Validate query is read-only
        query_lower = query.lower().strip()
        if not query_lower.startswith("select"):
            return "Error: Only SELECT queries are allowed"

        # Block dangerous keywords
        dangerous = ["insert", "update", "delete", "drop", "truncate", "alter", "create"]
        for word in dangerous:
            if word in query_lower:
                return f"Error: Query contains forbidden keyword: {word}"

        # Add project filter if querying runs/metrics/artifacts
        if "runs" in query_lower or "metrics" in query_lower or "artifacts" in query_lower:
            # Ensure we only query within the project
            if str(self.project_id) not in query:
                return "Error: Query must filter by current project_id"

        try:
            result = self.db.execute(text(query + " LIMIT 100"))
            rows = result.fetchall()
            columns = result.keys()

            if not rows:
                return "Query returned no results"

            # Format as simple table
            output = " | ".join(columns) + "\n"
            output += "-" * 40 + "\n"
            for row in rows[:20]:  # Limit display
                output += " | ".join(str(v)[:30] for v in row) + "\n"

            if len(rows) > 20:
                output += f"\n... and {len(rows) - 20} more rows"

            return output

        except Exception as e:
            return f"Query error: {str(e)}"

    async def _fetch_run(self, run_id: str) -> str:
        """Fetch run details."""
        run = self.db.query(Run).filter(Run.id == run_id).first()
        if not run:
            return f"Run {run_id} not found"

        return f"""
Run ID: {run.run_id}
Name: {run.name or 'Unnamed'}
Status: {run.status.value}
Created: {run.created_at}
Config: {run.config}
Summary: {run.summary}
"""

    async def _list_runs(self, params: dict) -> str:
        """List runs in the project."""
        query = self.db.query(Run).filter(
            Run.project_id == self.project_id,
            Run.deleted_at.is_(None),
        )

        if params.get("status"):
            from app.models.run import RunStatus
            try:
                query = query.filter(Run.status == RunStatus(params["status"]))
            except ValueError:
                pass

        limit = min(params.get("limit", 20), 50)
        runs = query.order_by(Run.created_at.desc()).limit(limit).all()

        if not runs:
            return "No runs found matching criteria"

        output = "Runs:\n"
        for run in runs:
            output += f"- {run.run_id}: {run.name or 'Unnamed'} ({run.status.value}) - {run.created_at}\n"

        return output

    async def _get_metrics(self, params: dict) -> str:
        """Get metrics for a run."""
        run_id = params["run_id"]
        metric_key = params.get("metric_key")

        query = self.db.query(Metric).filter(Metric.run_id == run_id)

        if metric_key:
            query = query.filter(Metric.key == metric_key)

        metrics = query.order_by(Metric.step).limit(100).all()

        if not metrics:
            return f"No metrics found for run {run_id}"

        # Group by key
        by_key = {}
        for m in metrics:
            if m.key not in by_key:
                by_key[m.key] = []
            by_key[m.key].append((m.step, m.value))

        output = f"Metrics for run {run_id}:\n"
        for key, values in by_key.items():
            last_value = values[-1][1]
            min_val = min(v[1] for v in values)
            max_val = max(v[1] for v in values)
            output += f"- {key}: last={last_value:.4f}, min={min_val:.4f}, max={max_val:.4f}, points={len(values)}\n"

        return output

    async def _list_artifacts(self, params: dict) -> str:
        """List artifacts in the project."""
        query = self.db.query(Artifact).filter(
            Artifact.project_id == self.project_id,
            Artifact.deleted_at.is_(None),
        )

        if params.get("type"):
            query = query.filter(Artifact.type == params["type"])

        artifacts = query.order_by(Artifact.updated_at.desc()).limit(20).all()

        if not artifacts:
            return "No artifacts found"

        output = "Artifacts:\n"
        for a in artifacts:
            output += f"- {a.name} ({a.type}): v{a.latest_version}\n"

        return output


async def answer_question(
    question: str,
    project_id: UUID,
    db: Session,
    agent_run_id: Optional[UUID] = None,
) -> dict:
    """Answer a question about a project's runs and experiments."""
    agent = QnAAgent(db=db, project_id=project_id, agent_run_id=agent_run_id)
    return await agent.run({"question": question})
