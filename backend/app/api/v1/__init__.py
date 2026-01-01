"""API v1 router."""

from fastapi import APIRouter

from app.api.v1 import (
    auth,
    users,
    organizations,
    projects,
    runs,
    metrics,
    artifacts,
    models,
    search,
    agents,
    admin,
)

api_router = APIRouter()

# Authentication
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])

# Users
api_router.include_router(users.router, prefix="/users", tags=["Users"])

# Organizations
api_router.include_router(organizations.router, prefix="/orgs", tags=["Organizations"])

# Projects
api_router.include_router(projects.router, prefix="/projects", tags=["Projects"])

# Runs and metrics
api_router.include_router(runs.router, prefix="/runs", tags=["Runs"])
api_router.include_router(metrics.router, prefix="/metrics", tags=["Metrics"])

# Ingestion endpoints (for SDK)
api_router.include_router(runs.ingest_router, prefix="/ingest", tags=["Ingestion"])

# Artifacts
api_router.include_router(artifacts.router, prefix="/artifacts", tags=["Artifacts"])

# Model registry
api_router.include_router(models.router, prefix="/models", tags=["Model Registry"])

# Search
api_router.include_router(search.router, prefix="/search", tags=["Search"])

# Agents (Q&A, summaries)
api_router.include_router(agents.router, prefix="/agents", tags=["Agents"])

# Admin
api_router.include_router(admin.router, prefix="/admin", tags=["Admin"])
