"""Base agent class and utilities for Claude Agent SDK integration."""

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID

import anthropic
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.models.audit import AgentRun

logger = get_logger(__name__)


class BaseAgent(ABC):
    """Base class for all agents."""

    def __init__(
        self,
        db: Session,
        agent_run_id: Optional[UUID] = None,
        model: str = None,
    ):
        self.db = db
        self.agent_run_id = agent_run_id
        self.model = model or settings.AGENT_MODEL
        self.client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

        self.tool_calls: list[dict] = []
        self.prompts: list[dict] = []
        self.responses: list[dict] = []
        self.input_tokens = 0
        self.output_tokens = 0

    @property
    @abstractmethod
    def name(self) -> str:
        """Agent name."""
        pass

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """System prompt for the agent."""
        pass

    @property
    def tools(self) -> list[dict]:
        """Available tools for the agent."""
        return []

    async def run(self, input_data: dict) -> dict:
        """Execute the agent with the given input."""
        try:
            result = await self._execute(input_data)
            self._update_agent_run(status="completed", output_data=result)
            return result
        except Exception as e:
            logger.error(
                "agent_error",
                agent=self.name,
                error=str(e),
                exc_info=True,
            )
            self._update_agent_run(
                status="failed",
                error_message=str(e),
            )
            raise

    @abstractmethod
    async def _execute(self, input_data: dict) -> dict:
        """Implement the agent's core logic."""
        pass

    def _call_claude(
        self,
        messages: list[dict],
        tools: Optional[list[dict]] = None,
        max_tokens: int = None,
    ) -> anthropic.types.Message:
        """Call Claude API and track usage."""
        max_tokens = max_tokens or settings.AGENT_MAX_TOKENS

        # Record prompt
        self.prompts.append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "messages": messages,
        })

        kwargs = {
            "model": self.model,
            "max_tokens": max_tokens,
            "system": self.system_prompt,
            "messages": messages,
        }

        if tools:
            kwargs["tools"] = tools

        response = self.client.messages.create(**kwargs)

        # Track usage
        self.input_tokens += response.usage.input_tokens
        self.output_tokens += response.usage.output_tokens

        # Record response
        self.responses.append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "content": [block.model_dump() for block in response.content],
            "stop_reason": response.stop_reason,
        })

        return response

    def _record_tool_call(
        self,
        tool_name: str,
        tool_input: dict,
        tool_output: Any,
    ):
        """Record a tool call for auditing."""
        self.tool_calls.append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "tool_name": tool_name,
            "input": tool_input,
            "output": str(tool_output)[:1000],  # Truncate large outputs
        })

    def _update_agent_run(
        self,
        status: str,
        output_data: Optional[dict] = None,
        error_message: Optional[str] = None,
    ):
        """Update the agent run record in the database."""
        if not self.agent_run_id:
            return

        agent_run = self.db.query(AgentRun).filter(
            AgentRun.id == self.agent_run_id
        ).first()

        if agent_run:
            agent_run.status = status
            agent_run.finished_at = datetime.now(timezone.utc)
            agent_run.tool_calls = self.tool_calls
            agent_run.prompts = self.prompts
            agent_run.responses = self.responses
            agent_run.input_tokens = self.input_tokens
            agent_run.output_tokens = self.output_tokens

            if output_data:
                agent_run.output_data = output_data
            if error_message:
                agent_run.error_message = error_message

            self.db.commit()


# Tool definitions that agents can use
AGENT_TOOLS = {
    "db_query": {
        "name": "db_query",
        "description": "Execute a read-only SQL query against the database. Returns up to 100 rows.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The SQL SELECT query to execute. Must be read-only.",
                },
            },
            "required": ["query"],
        },
    },
    "fetch_run": {
        "name": "fetch_run",
        "description": "Fetch details of a specific run by ID.",
        "input_schema": {
            "type": "object",
            "properties": {
                "run_id": {
                    "type": "string",
                    "description": "The UUID of the run to fetch.",
                },
            },
            "required": ["run_id"],
        },
    },
    "fetch_project": {
        "name": "fetch_project",
        "description": "Fetch details of a project by ID.",
        "input_schema": {
            "type": "object",
            "properties": {
                "project_id": {
                    "type": "string",
                    "description": "The UUID of the project to fetch.",
                },
            },
            "required": ["project_id"],
        },
    },
    "list_runs": {
        "name": "list_runs",
        "description": "List runs in a project with optional filters.",
        "input_schema": {
            "type": "object",
            "properties": {
                "project_id": {
                    "type": "string",
                    "description": "The UUID of the project.",
                },
                "status": {
                    "type": "string",
                    "description": "Filter by status (running, completed, failed).",
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of runs to return (default 20).",
                },
            },
            "required": ["project_id"],
        },
    },
    "get_metrics": {
        "name": "get_metrics",
        "description": "Get metric values for a run.",
        "input_schema": {
            "type": "object",
            "properties": {
                "run_id": {
                    "type": "string",
                    "description": "The UUID of the run.",
                },
                "metric_key": {
                    "type": "string",
                    "description": "The metric key to fetch (optional, returns all if not specified).",
                },
            },
            "required": ["run_id"],
        },
    },
    "list_artifacts": {
        "name": "list_artifacts",
        "description": "List artifacts in a project.",
        "input_schema": {
            "type": "object",
            "properties": {
                "project_id": {
                    "type": "string",
                    "description": "The UUID of the project.",
                },
                "type": {
                    "type": "string",
                    "description": "Filter by artifact type.",
                },
            },
            "required": ["project_id"],
        },
    },
}
