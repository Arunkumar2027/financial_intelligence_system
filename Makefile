# ─────────────────────────────────────────────────────────────────────────────
# Multi-Agent Financial Intelligence System — Makefile
# ─────────────────────────────────────────────────────────────────────────────

.PHONY: help install dev test lint format type-check clean \
        docker-build docker-up docker-down docker-logs \
        migrate seed ingest-sample

PYTHON   := python3
PIP      := pip3
APP      := api.main:app
HOST     := 0.0.0.0
PORT     := 8000

# ── Help ──────────────────────────────────────────────────────────────────────
help: ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
	  | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-22s\033[0m %s\n", $$1, $$2}'

# ── Setup ─────────────────────────────────────────────────────────────────────
install: ## Install all Python dependencies
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt
	$(PYTHON) -m spacy download en_core_web_sm

install-dev: install ## Install dev/test extras
	$(PIP) install ruff mypy pytest-env

env: ## Copy .env.example → .env
	@if [ ! -f .env ]; then \
	  cp .env.example .env; \
	  echo "✅  .env created — fill in your secrets before running."; \
	else \
	  echo "⚠️   .env already exists — skipping."; \
	fi

# ── Run ───────────────────────────────────────────────────────────────────────
dev: ## Start development server with hot-reload
	uvicorn $(APP) --host $(HOST) --port $(PORT) --reload --log-level debug

run: ## Start production server
	uvicorn $(APP) --host $(HOST) --port $(PORT) --workers 4

worker: ## Start Celery worker
	celery -A pipelines.celery_app worker --loglevel=info --concurrency=4

# ── Testing ───────────────────────────────────────────────────────────────────
test: ## Run test suite
	pytest

test-fast: ## Run tests without coverage
	pytest --no-cov -x

test-watch: ## Run tests in watch mode
	pytest-watch -- -v --no-cov

test-integration: ## Run only integration tests
	pytest tests/test_api.py -v

# ── Code Quality ──────────────────────────────────────────────────────────────
lint: ## Lint with ruff
	ruff check . --fix

format: ## Format with ruff
	ruff format .

type-check: ## Run mypy type checks
	mypy agents/ api/ core/ db/ pipelines/ --ignore-missing-imports

check: lint format type-check ## Run all code quality checks

# ── Docker ────────────────────────────────────────────────────────────────────
docker-build: ## Build all Docker images
	docker compose build --no-cache

docker-up: ## Start all services (detached)
	docker compose up -d
	@echo "✅  Services running. API: http://localhost:8000/api/docs"

docker-down: ## Stop and remove all containers
	docker compose down -v

docker-restart: docker-down docker-up ## Restart all services

docker-logs: ## Tail logs from API container
	docker compose logs -f api

docker-ps: ## Show container status
	docker compose ps

# ── Database ──────────────────────────────────────────────────────────────────
migrate: ## Run Alembic migrations
	alembic upgrade head

migrate-new: ## Create a new migration (requires MSG=)
	alembic revision --autogenerate -m "$(MSG)"

migrate-down: ## Roll back last migration
	alembic downgrade -1

# ── Data ──────────────────────────────────────────────────────────────────────
seed: ## Seed sample data
	$(PYTHON) scripts/seed_data.py

ingest-sample: ## Ingest sample financial documents
	$(PYTHON) scripts/ingest_sample_docs.py

# ── Maintenance ───────────────────────────────────────────────────────────────
clean: ## Remove build artefacts and cache
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null; true
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache htmlcov .mypy_cache .ruff_cache dist build *.egg-info

clean-data: ## Remove all uploaded files and generated reports
	rm -rf data/uploads/* data/processed/* data/reports/*
	@echo "✅  Data directories cleared."
