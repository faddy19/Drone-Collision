"""Tests for run endpoints."""

import pytest
from uuid import uuid4


def test_ingest_run(client, test_project, auth_headers):
    """Test creating a new run via ingestion endpoint."""
    response = client.post(
        "/api/v1/ingest/run",
        json={
            "project": f"test-org/test-project",
            "name": "My Training Run",
            "config": {"learning_rate": 0.001, "batch_size": 32},
            "tags": [{"key": "experiment", "value": "baseline"}],
        },
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert "run_id" in data
    assert "run_uuid" in data
    assert data["status"] == "running"


def test_ingest_metrics(client, test_project, auth_headers):
    """Test logging metrics to a run."""
    # First create a run
    run_response = client.post(
        "/api/v1/ingest/run",
        json={"project": "test-org/test-project", "name": "Test Run"},
        headers=auth_headers,
    )
    run_id = run_response.json()["run_id"]

    # Log metrics
    response = client.post(
        "/api/v1/ingest/metrics",
        json={
            "run_id": run_id,
            "metrics": [
                {"key": "loss", "value": 0.5, "step": 0},
                {"key": "loss", "value": 0.3, "step": 1},
                {"key": "accuracy", "value": 0.85, "step": 1},
            ],
        },
    )
    assert response.status_code == 200
    assert response.json()["count"] == 3


def test_finish_run(client, test_project, auth_headers):
    """Test finishing a run."""
    # Create a run
    run_response = client.post(
        "/api/v1/ingest/run",
        json={"project": "test-org/test-project", "name": "Test Run"},
        headers=auth_headers,
    )
    run_id = run_response.json()["run_id"]

    # Finish run
    response = client.post(
        "/api/v1/ingest/finish",
        json={
            "run_id": run_id,
            "status": "completed",
            "summary": {"final_loss": 0.1},
        },
    )
    assert response.status_code == 200
    assert response.json()["final_status"] == "completed"


def test_list_runs(client, test_project, auth_headers):
    """Test listing runs in a project."""
    # Create a few runs
    for i in range(3):
        client.post(
            "/api/v1/ingest/run",
            json={"project": "test-org/test-project", "name": f"Run {i}"},
            headers=auth_headers,
        )

    # List runs
    response = client.get(
        "/api/v1/runs",
        params={"project_id": str(test_project.id)},
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 3
    assert len(data["items"]) == 3


def test_get_run_detail(client, test_project, auth_headers):
    """Test getting run details."""
    # Create a run
    run_response = client.post(
        "/api/v1/ingest/run",
        json={
            "project": "test-org/test-project",
            "name": "Detailed Run",
            "config": {"lr": 0.01},
        },
        headers=auth_headers,
    )
    run_uuid = run_response.json()["run_uuid"]

    # Get details
    response = client.get(f"/api/v1/runs/{run_uuid}", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Detailed Run"
    assert data["config"]["lr"] == 0.01
