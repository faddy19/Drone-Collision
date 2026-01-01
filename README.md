# EurW&B - European Weights & Biases

🇪🇺 EU-First MLOps Experiment Tracking Platform with Agentic AI Features

[![CI](https://github.com/eurwb/eurwb/actions/workflows/ci.yml/badge.svg)](https://github.com/eurwb/eurwb/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

## Overview

EurW&B is an open-source MLOps platform similar to Weights & Biases, designed with EU-first principles:
- **GDPR Compliant**: Data residency controls, export/delete features, audit logs
- **EU Hosted**: Default deployment in EU regions
- **Agentic AI**: Claude-powered features for automated insights and Q&A
- **Self-Hostable**: Deploy on your own infrastructure

## Features

### Core MLOps
- **Experiment Tracking**: Log runs, metrics, hyperparameters, and system info
- **Artifacts**: Version datasets, models, and files with full lineage
- **Model Registry**: Manage model versions with staging/production stages
- **Dashboards**: Visualize metrics, compare runs, track progress

### Agentic AI (Claude-powered)
- **Ask Your Experiments**: Natural language Q&A over runs and metrics
- **Weekly Summaries**: Auto-generated project reports
- **Anomaly Detection**: Automatic flagging of metric drift and failures
- **Auditable**: All AI interactions logged for compliance

### EU Compliance
- **GDPR Features**: Data export, deletion, retention policies
- **Audit Logs**: Complete activity tracking
- **RBAC**: Role-based access control
- **Data Residency**: EU region by default

## Quick Start

### Prerequisites
- Docker & Docker Compose
- Node.js 20+ (for frontend development)
- Python 3.11+ (for backend development)

### One-Command Setup

```bash
# Clone the repository
git clone https://github.com/eurwb/eurwb.git
cd eurwb

# Start all services
docker-compose up -d

# Access the application
# Frontend: http://localhost:3000
# API: http://localhost:8000
# MinIO Console: http://localhost:9001
```

### Using the Python SDK

```bash
pip install eurwb
```

```python
import eurwb

# Initialize a run
run = eurwb.init(
    project="my-org/my-project",
    config={
        "learning_rate": 0.001,
        "epochs": 10,
    }
)

# Log metrics
for epoch in range(10):
    loss = train_epoch()
    run.log({"loss": loss, "epoch": epoch})

# Log model artifact
run.log_artifact("model.pt", name="trained-model", type="model")

# Finish
run.finish()
```

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Frontend (Next.js)                        │
├─────────────────────────────────────────────────────────────────┤
│                        Backend (FastAPI)                         │
├─────────────┬─────────────┬─────────────┬─────────────┬─────────┤
│  Auth API   │  Runs API   │ Artifacts   │  Models     │ Agents  │
├─────────────┴─────────────┴─────────────┴─────────────┴─────────┤
│                       Services Layer                             │
│         Storage │ Queue │ Agents (Claude SDK)                   │
├─────────────────────────────────────────────────────────────────┤
│   PostgreSQL    │    Redis     │    MinIO (S3)                  │
└─────────────────────────────────────────────────────────────────┘
```

## Project Structure

```
├── backend/           # FastAPI backend
│   ├── app/
│   │   ├── api/      # API endpoints
│   │   ├── core/     # Config, security, logging
│   │   ├── db/       # Database setup
│   │   ├── models/   # SQLAlchemy models
│   │   ├── schemas/  # Pydantic schemas
│   │   └── services/ # Business logic & agents
│   ├── migrations/   # Alembic migrations
│   └── tests/        # Backend tests
├── frontend/         # Next.js frontend
│   └── src/
│       ├── app/      # App router pages
│       ├── components/
│       └── lib/      # API client, state
├── sdk/python/       # Python SDK
├── agents/           # Agent orchestration
├── infra/            # Docker, Helm charts
└── docs/             # Documentation
```

## Development

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Run migrations
alembic upgrade head

# Start dev server
uvicorn app.main:app --reload
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

### Running Tests

```bash
# Backend
cd backend
pytest tests/ -v

# SDK
cd sdk/python
pytest tests/ -v
```

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | Required |
| `REDIS_URL` | Redis connection string | `redis://localhost:6379/0` |
| `MINIO_ENDPOINT` | MinIO/S3 endpoint | `localhost:9000` |
| `SECRET_KEY` | JWT signing key | Required |
| `ANTHROPIC_API_KEY` | Claude API key (for agents) | Optional |
| `DATA_REGION` | Default data region | `eu-central-1` |

See [docs/configuration.md](docs/configuration.md) for full list.

## Deployment

### Self-Hosted (Kubernetes)

```bash
helm install eurwb ./infra/helm \
  --set postgres.enabled=true \
  --set redis.enabled=true \
  --set minio.enabled=true
```

See [docs/deployment.md](docs/deployment.md) for detailed instructions.

## Security

- JWT-based authentication with refresh tokens
- RBAC with owner/admin/editor/viewer roles
- Audit logging for all significant actions
- Encryption in transit (TLS) and at rest
- GDPR-compliant data handling

See [docs/security/README.md](docs/security/README.md) for security checklist.

## Contributing

Contributions are welcome! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## License

Apache 2.0 - See [LICENSE](LICENSE) for details.

## Support

- Documentation: [docs/](docs/)
- Issues: [GitHub Issues](https://github.com/eurwb/eurwb/issues)
- Discussions: [GitHub Discussions](https://github.com/eurwb/eurwb/discussions)
