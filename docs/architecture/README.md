# EurW&B Architecture

## Overview

EurW&B is a full-stack MLOps platform with the following components:

## Components

### Backend (FastAPI)

The backend is a Python FastAPI application providing:

- **REST API**: Full CRUD for runs, artifacts, models, users, orgs
- **Authentication**: JWT-based with refresh tokens, OIDC support
- **Authorization**: RBAC with role hierarchy
- **Task Queue**: Redis Queue (RQ) for background jobs
- **Object Storage**: S3-compatible (MinIO) for artifacts

### Frontend (Next.js)

Single-page application with:

- **React 18** with Server Components
- **TanStack Query** for data fetching
- **Zustand** for state management
- **Tailwind CSS** for styling
- **Recharts** for visualizations

### Python SDK

Client library mimicking W&B-style API:

- `eurwb.init()` - Start a run
- `eurwb.log()` - Log metrics
- `eurwb.log_artifact()` - Upload artifacts
- `eurwb.finish()` - Complete run

### Agentic Layer

Claude-powered AI features:

- **QnA Agent**: Answer questions about runs/metrics
- **Summary Agent**: Generate weekly reports
- **Anomaly Agent**: Detect metric drift and failures

## Data Model

```
Organizations
  └── Projects
        ├── Runs
        │     └── Metrics
        ├── Artifacts
        │     └── Versions
        └── Models
              └── Versions
                    └── Approvals
```

## Request Flow

```
Client → Frontend → Backend API → Database
                  → Task Queue → Worker → Storage
                  → Agent → Claude API
```

## Technology Choices

| Component | Technology | Justification |
|-----------|------------|---------------|
| Backend | FastAPI | Async, type hints, auto docs |
| Database | PostgreSQL | JSONB, reliability, EU hosting |
| Queue | Redis + RQ | Simple, proven, low overhead |
| Storage | MinIO | S3-compatible, self-hostable |
| Frontend | Next.js | SSR, React ecosystem |
| Agents | Claude SDK | Best-in-class reasoning |

## Scalability

- Horizontal scaling: Stateless backend behind load balancer
- Database: Read replicas, connection pooling
- Storage: S3-compatible allows any provider
- Queue: Redis clustering for high throughput

## Security Architecture

See [security/README.md](../security/README.md) for details.
