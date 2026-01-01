# EurW&B Makefile

.PHONY: help dev build test lint clean docker-up docker-down migrate demo

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# Development
dev: ## Start development environment
	docker-compose up -d postgres redis minio minio-setup
	@echo "Waiting for services to start..."
	@sleep 5
	cd backend && uvicorn app.main:app --reload &
	cd frontend && npm run dev

docker-up: ## Start all services with Docker Compose
	docker-compose up -d

docker-down: ## Stop all services
	docker-compose down

docker-logs: ## View Docker logs
	docker-compose logs -f

# Database
migrate: ## Run database migrations
	cd backend && alembic upgrade head

migrate-create: ## Create a new migration (usage: make migrate-create name="migration_name")
	cd backend && alembic revision --autogenerate -m "$(name)"

# Testing
test: ## Run all tests
	cd backend && pytest tests/ -v
	cd sdk/python && pytest tests/ -v

test-backend: ## Run backend tests
	cd backend && pytest tests/ -v --cov=app

test-sdk: ## Run SDK tests
	cd sdk/python && pytest tests/ -v

# Linting
lint: ## Run linters
	cd backend && ruff check . && mypy app --ignore-missing-imports
	cd frontend && npm run lint

lint-fix: ## Fix linting issues
	cd backend && ruff check . --fix
	cd frontend && npm run lint -- --fix

# Build
build: ## Build Docker images
	docker-compose build

build-backend: ## Build backend image
	docker build -t eurwb-backend:dev ./backend

build-frontend: ## Build frontend image
	docker build -t eurwb-frontend:dev ./frontend

# SDK
sdk-install: ## Install SDK in development mode
	cd sdk/python && pip install -e ".[dev]"

# Demo
demo: ## Run demo script
	python infra/scripts/demo.py

# Cleanup
clean: ## Clean up generated files
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type d -name .pytest_cache -exec rm -rf {} +
	find . -type d -name .mypy_cache -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	cd frontend && rm -rf .next node_modules

clean-docker: ## Remove Docker volumes and images
	docker-compose down -v --rmi local

# Production
prod-build: ## Build production images
	docker build -t eurwb-backend:latest ./backend
	docker build -t eurwb-frontend:latest ./frontend

# Secrets
gen-secret: ## Generate a secure secret key
	@python -c "import secrets; print(secrets.token_urlsafe(32))"
