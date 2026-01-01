"""Run class for experiment tracking."""

import hashlib
import os
import platform
import socket
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from eurwb.client import EurWBClient


class Run:
    """Represents an experiment run."""

    def __init__(
        self,
        client: EurWBClient,
        project: str,
        config: dict,
        name: str | None = None,
        tags: list[str] | None = None,
        notes: str | None = None,
        resume: bool = False,
        run_id: str | None = None,
    ):
        self.client = client
        self.project = project
        self.config = config
        self.name = name
        self.tags = tags or []
        self.notes = notes
        self.resume = resume

        # Run state
        self._run_id = run_id
        self._run_uuid: str | None = None
        self._project_id: str | None = None
        self._step = 0
        self._started = False
        self._finished = False
        self._summary: dict = {}

        # Metrics buffer for batching
        self._metrics_buffer: list[dict] = []
        self._buffer_lock = threading.Lock()
        self._flush_thread: threading.Thread | None = None
        self._stop_flush = threading.Event()

    @property
    def id(self) -> str | None:
        """Get the run ID."""
        return self._run_id

    @property
    def url(self) -> str | None:
        """Get the URL to view this run."""
        if self._run_uuid:
            return f"{self.client.config.api_url}/runs/{self._run_uuid}"
        return None

    def start(self) -> None:
        """Start the run."""
        if self._started:
            return

        # Gather system info
        git_info = self._get_git_info()

        data = {
            "project": self.project,
            "run_id": self._run_id,
            "name": self.name,
            "config": self.config,
            "tags": [{"key": tag, "value": None} for tag in self.tags],
            "notes": self.notes,
            "host": socket.gethostname(),
            "username": os.environ.get("USER", os.environ.get("USERNAME", "unknown")),
            **git_info,
        }

        response = self.client.create_run(data)
        self._run_id = response["run_id"]
        self._run_uuid = response["run_uuid"]
        self._project_id = response["project_id"]
        self._started = True

        # Start background flush thread
        self._start_flush_thread()

        print(f"🚀 Run started: {self._run_id}")
        print(f"   View at: {self.url}")

    def log(
        self,
        data: dict[str, Any],
        step: int | None = None,
        commit: bool = True,
    ) -> None:
        """
        Log metrics.

        Args:
            data: Dictionary of metric key-value pairs
            step: Step number (auto-incremented if not provided)
            commit: Whether to send immediately
        """
        if not self._started:
            raise RuntimeError("Run not started. Call start() first.")

        if self._finished:
            raise RuntimeError("Cannot log to finished run.")

        if step is None:
            step = self._step
            self._step += 1
        else:
            self._step = max(self._step, step + 1)

        timestamp = datetime.now(timezone.utc).isoformat()

        with self._buffer_lock:
            for key, value in data.items():
                if isinstance(value, (int, float)):
                    self._metrics_buffer.append({
                        "key": key,
                        "value": float(value),
                        "step": step,
                        "timestamp": timestamp,
                    })
                    # Update summary with latest value
                    self._summary[key] = float(value)

        if commit and len(self._metrics_buffer) >= self.client.config.batch_size:
            self._flush_metrics()

    def log_artifact(
        self,
        path: str,
        name: str | None = None,
        type: str = "file",
        metadata: dict | None = None,
    ) -> None:
        """
        Log an artifact (file or directory).

        Args:
            path: Path to the file or directory
            name: Artifact name (defaults to filename)
            type: Artifact type (file, model, dataset, etc.)
            metadata: Optional metadata
        """
        if not self._started:
            raise RuntimeError("Run not started. Call start() first.")

        path_obj = Path(path)
        if not path_obj.exists():
            raise FileNotFoundError(f"Path not found: {path}")

        artifact_name = name or path_obj.name

        # Get list of files
        if path_obj.is_dir():
            files = [str(f.relative_to(path_obj)) for f in path_obj.rglob("*") if f.is_file()]
        else:
            files = [path_obj.name]

        # Request upload URLs
        response = self.client.request_artifact_upload({
            "artifact_name": artifact_name,
            "artifact_type": type,
            "project_id": self._project_id,
            "run_id": self._run_uuid,
            "files": files,
            "metadata": metadata or {},
        })

        artifact_id = response["artifact_id"]
        version = response["version"]
        upload_urls = response["upload_urls"]

        # Upload files
        total_size = 0
        file_digests = {}

        for filename, url in upload_urls.items():
            if path_obj.is_dir():
                file_path = path_obj / filename
            else:
                file_path = path_obj

            content = file_path.read_bytes()
            total_size += len(content)
            file_digests[filename] = hashlib.sha256(content).hexdigest()

            self.client.upload_file(url, content)

        # Complete upload with manifest
        overall_digest = hashlib.sha256(
            "".join(sorted(file_digests.values())).encode()
        ).hexdigest()

        self.client.complete_artifact_upload(artifact_id, version, {
            "artifact_id": artifact_id,
            "digest": overall_digest,
            "storage_uri": f"artifacts/{artifact_id}/v{version}",
            "size_bytes": total_size,
            "manifest": {"files": files, "digests": file_digests},
            "metadata": metadata or {},
            "source_run_id": self._run_uuid,
        })

        print(f"📦 Artifact logged: {artifact_name} v{version}")

    def finish(self, exit_code: int = 0) -> None:
        """
        Finish the run.

        Args:
            exit_code: Exit code (0 for success, non-zero for failure)
        """
        if not self._started:
            return

        if self._finished:
            return

        # Stop flush thread
        self._stop_flush.set()
        if self._flush_thread:
            self._flush_thread.join(timeout=5)

        # Final flush
        self._flush_metrics()

        # Mark as finished
        status = "completed" if exit_code == 0 else "failed"
        self.client.finish_run(self._run_id, status=status, summary=self._summary)
        self._finished = True

        print(f"✅ Run finished: {self._run_id} ({status})")

    def _flush_metrics(self) -> None:
        """Flush buffered metrics to the API."""
        with self._buffer_lock:
            if not self._metrics_buffer:
                return

            metrics = self._metrics_buffer.copy()
            self._metrics_buffer.clear()

        try:
            self.client.log_metrics(self._run_id, metrics)
        except Exception as e:
            # On error, add back to buffer
            with self._buffer_lock:
                self._metrics_buffer = metrics + self._metrics_buffer
            print(f"⚠️  Failed to flush metrics: {e}")

    def _start_flush_thread(self) -> None:
        """Start background thread for periodic metric flushing."""
        def flush_loop():
            while not self._stop_flush.wait(timeout=self.client.config.flush_interval):
                self._flush_metrics()

        self._flush_thread = threading.Thread(target=flush_loop, daemon=True)
        self._flush_thread.start()

    def _get_git_info(self) -> dict:
        """Get git repository information."""
        info = {}
        try:
            # Get commit
            result = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode == 0:
                info["git_commit"] = result.stdout.strip()

            # Get branch
            result = subprocess.run(
                ["git", "rev-parse", "--abbrev-ref", "HEAD"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode == 0:
                info["git_branch"] = result.stdout.strip()

            # Get remote URL
            result = subprocess.run(
                ["git", "config", "--get", "remote.origin.url"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode == 0:
                info["git_repo"] = result.stdout.strip()

            # Check if dirty
            result = subprocess.run(
                ["git", "status", "--porcelain"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode == 0:
                info["git_dirty"] = "true" if result.stdout.strip() else "false"

        except Exception:
            pass

        return info

    def __enter__(self):
        """Context manager entry."""
        if not self._started:
            self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        exit_code = 1 if exc_type is not None else 0
        self.finish(exit_code=exit_code)
