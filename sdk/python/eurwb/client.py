"""HTTP Client for EurW&B API."""

from typing import Any
import httpx

from eurwb.config import Config


class EurWBClient:
    """HTTP client for communicating with EurW&B API."""

    def __init__(self, config: Config):
        self.config = config
        self._client = httpx.Client(
            base_url=config.api_url,
            headers=config.headers,
            timeout=config.timeout,
        )

    def __del__(self):
        self.close()

    def close(self):
        """Close the HTTP client."""
        if hasattr(self, "_client"):
            self._client.close()

    def _handle_response(self, response: httpx.Response) -> dict:
        """Handle API response."""
        if response.status_code >= 400:
            try:
                error = response.json()
                message = error.get("detail", response.text)
            except Exception:
                message = response.text
            raise APIError(response.status_code, message)
        return response.json()

    # Run endpoints
    def create_run(self, data: dict) -> dict:
        """Create a new run."""
        response = self._client.post("/api/v1/ingest/run", json=data)
        return self._handle_response(response)

    def finish_run(self, run_id: str, status: str = "completed", summary: dict | None = None) -> dict:
        """Mark a run as finished."""
        data = {"run_id": run_id, "status": status, "summary": summary or {}}
        response = self._client.post("/api/v1/ingest/finish", json=data)
        return self._handle_response(response)

    def log_metrics(self, run_id: str, metrics: list[dict]) -> dict:
        """Log metrics for a run."""
        data = {"run_id": run_id, "metrics": metrics}
        response = self._client.post("/api/v1/ingest/metrics", json=data)
        return self._handle_response(response)

    def get_run(self, run_id: str) -> dict:
        """Get run details."""
        response = self._client.get(f"/api/v1/runs/{run_id}")
        return self._handle_response(response)

    # Artifact endpoints
    def request_artifact_upload(self, data: dict) -> dict:
        """Request pre-signed URLs for artifact upload."""
        response = self._client.post("/api/v1/artifacts/upload", json=data)
        return self._handle_response(response)

    def complete_artifact_upload(self, artifact_id: str, version: int, data: dict) -> dict:
        """Complete artifact upload with manifest."""
        response = self._client.post(
            f"/api/v1/artifacts/{artifact_id}/versions",
            json=data,
        )
        return self._handle_response(response)

    def upload_file(self, url: str, content: bytes, content_type: str = "application/octet-stream") -> None:
        """Upload a file to a pre-signed URL."""
        # Use a separate client for S3 uploads (different base URL)
        with httpx.Client() as client:
            response = client.put(
                url,
                content=content,
                headers={"Content-Type": content_type},
            )
            if response.status_code >= 400:
                raise APIError(response.status_code, f"Upload failed: {response.text}")

    # Project endpoints
    def get_project(self, org_slug: str, project_slug: str) -> dict:
        """Get project by slug."""
        response = self._client.get(f"/api/v1/projects/by-slug/{org_slug}/{project_slug}")
        return self._handle_response(response)

    def list_runs(self, project_id: str, **params) -> dict:
        """List runs in a project."""
        response = self._client.get(f"/api/v1/runs", params={"project_id": project_id, **params})
        return self._handle_response(response)


class APIError(Exception):
    """API error with status code."""

    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(f"API Error {status_code}: {message}")
