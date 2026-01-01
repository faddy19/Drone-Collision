#!/usr/bin/env python3
"""
Demo script for EurW&B.

This script demonstrates the key features of EurW&B by:
1. Creating a user and organization
2. Creating a project
3. Running a simulated training loop
4. Logging metrics and artifacts

Usage:
    python demo.py

Requirements:
    pip install httpx
"""

import httpx
import time
import random
import math

API_URL = "http://localhost:8000/api/v1"


def main():
    print("🇪🇺 EurW&B Demo Script")
    print("=" * 50)

    client = httpx.Client(base_url=API_URL, timeout=30.0)

    # 1. Register a user
    print("\n1. Registering demo user...")
    try:
        response = client.post(
            "/auth/register",
            json={
                "email": "demo@eurwb.io",
                "password": "demopassword123",
                "full_name": "Demo User",
                "privacy_consent": True,
            },
        )
        if response.status_code == 201:
            print("   ✅ User created: demo@eurwb.io")
        elif response.status_code == 400:
            print("   ℹ️  User already exists, continuing...")
        else:
            print(f"   ❌ Error: {response.text}")
    except Exception as e:
        print(f"   ❌ Error: {e}")

    # 2. Login
    print("\n2. Logging in...")
    response = client.post(
        "/auth/login",
        json={"email": "demo@eurwb.io", "password": "demopassword123"},
    )
    if response.status_code != 200:
        print(f"   ❌ Login failed: {response.text}")
        return

    tokens = response.json()
    access_token = tokens["access_token"]
    client.headers["Authorization"] = f"Bearer {access_token}"
    print("   ✅ Logged in successfully")

    # 3. Create organization
    print("\n3. Creating organization...")
    try:
        response = client.post(
            "/orgs",
            json={
                "name": "Demo Organization",
                "slug": "demo-org",
                "description": "Demo organization for testing",
                "data_region": "eu-central-1",
            },
        )
        if response.status_code == 201:
            org = response.json()
            print(f"   ✅ Organization created: {org['name']}")
        elif response.status_code == 400:
            print("   ℹ️  Organization already exists")
            response = client.get("/orgs")
            orgs = response.json()
            org = orgs[0] if orgs else None
        else:
            print(f"   ❌ Error: {response.text}")
            return
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return

    # 4. Create project
    print("\n4. Creating project...")
    try:
        response = client.post(
            f"/projects?org_id={org['id']}",
            json={
                "name": "MNIST Classification",
                "slug": "mnist-classification",
                "description": "Demo project for MNIST digit classification",
            },
        )
        if response.status_code == 201:
            project = response.json()
            print(f"   ✅ Project created: {project['name']}")
        elif response.status_code == 400:
            print("   ℹ️  Project already exists")
            response = client.get(f"/projects?org_id={org['id']}")
            projects = response.json()
            project = projects["items"][0] if projects.get("items") else None
        else:
            print(f"   ❌ Error: {response.text}")
            return
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return

    # 5. Simulate training runs
    print("\n5. Simulating training runs...")

    configs = [
        {"learning_rate": 0.001, "batch_size": 32, "optimizer": "adam"},
        {"learning_rate": 0.01, "batch_size": 64, "optimizer": "sgd"},
        {"learning_rate": 0.0001, "batch_size": 128, "optimizer": "adam"},
    ]

    for i, config in enumerate(configs):
        print(f"\n   Run {i + 1}/{len(configs)}: lr={config['learning_rate']}, bs={config['batch_size']}")

        # Create run
        response = client.post(
            "/ingest/run",
            json={
                "project": "demo-org/mnist-classification",
                "name": f"training-run-{i + 1}",
                "config": config,
                "tags": [{"key": "experiment", "value": "demo"}],
            },
        )

        if response.status_code != 200:
            print(f"      ❌ Failed to create run: {response.text}")
            continue

        run_data = response.json()
        run_id = run_data["run_id"]
        print(f"      Run ID: {run_id}")

        # Simulate training loop
        epochs = 10
        base_loss = random.uniform(2.0, 3.0)

        for epoch in range(epochs):
            # Simulate metrics
            loss = base_loss * math.exp(-0.3 * epoch) + random.uniform(0, 0.1)
            accuracy = 1 - loss / 3 + random.uniform(-0.02, 0.02)
            accuracy = max(0, min(1, accuracy))

            # Log metrics
            client.post(
                "/ingest/metrics",
                json={
                    "run_id": run_id,
                    "metrics": [
                        {"key": "loss", "value": loss, "step": epoch},
                        {"key": "accuracy", "value": accuracy, "step": epoch},
                    ],
                },
            )

            print(f"      Epoch {epoch + 1}/{epochs}: loss={loss:.4f}, acc={accuracy:.4f}")
            time.sleep(0.1)  # Small delay for realism

        # Finish run
        response = client.post(
            "/ingest/finish",
            json={
                "run_id": run_id,
                "status": "completed",
                "summary": {
                    "final_loss": loss,
                    "final_accuracy": accuracy,
                },
            },
        )
        print(f"      ✅ Run completed")

    print("\n" + "=" * 50)
    print("🎉 Demo completed!")
    print("\nYou can now:")
    print("  - View the dashboard at http://localhost:3000")
    print("  - Explore the API at http://localhost:8000/docs")
    print("  - Log in with demo@eurwb.io / demopassword123")
    print("\nTo use the Python SDK:")
    print("  pip install -e sdk/python")
    print("  python -c \"import eurwb; run = eurwb.init(project='demo-org/mnist-classification')\"")


if __name__ == "__main__":
    main()
