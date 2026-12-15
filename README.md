# ChronicCare

> **Non-Clinical Research Prototype**
> ChronicCare is a research prototype for structured clinical decision-support review. It is **not** a clinically validated system, **not** intended for autonomous diagnosis, prescribing, or treatment-plan execution, and **must not** be used for real-world patient care.

## Project Purpose

ChronicCare investigates whether a versioned, deterministic applicability and co-applicability pipeline—supported by version-bound evidence retrieval and item-level verification—produces fewer false-applicable, false-conflict, stale-data-based, and unsupported plan items than comparable LLM-based approaches (RAG-only and single-agent baselines).

### Research Scope
- **Conditions in scope**: Adults with Type 2 Diabetes Mellitus (T2DM), Hypertension (HTN), and Chronic Kidney Disease (CKD).
- **Frozen 5-document guideline corpus**:
  - `G01`: KDIGO CKD Guideline (2024)
  - `G02`: ADA Standards of Care in Diabetes (2026)
  - `G03`: AHA/ACC High Blood Pressure Guideline (2025)
  - `G04`: KDIGO Diabetes Management in CKD (2022)
  - `G05`: ADA–KDIGO Diabetes Management in CKD Consensus Report (2022)
- **Product boundaries**:
  - **Doctor / Reviewer Workspace**: Inspect patient facts, applicability labels (`APPLICABLE`, `NOT_APPLICABLE`, `UNKNOWN`), co-applicability findings (`COMPATIBLE`, `CONFLICT`, `UNKNOWN` / `NOT_EVALUATED`), source evidence, and verification results; approve, reject, or hold items.
  - **Restricted Patient-View Prototype**: Displays only clinician-approved summaries and safe, limited explanations.

## Architecture

ChronicCare follows a **modular monolith** architecture:
- **Backend (`backend/`)**: FastAPI, Pydantic, SQLAlchemy, Alembic
- **Frontend (`frontend/`)**: React, TypeScript, Tailwind CSS, Vite
- **Database**: PostgreSQL with `pgvector` (FTS + vector search + RRF)
- **Runtime & CI**: Docker Compose, GitHub Actions, `pytest`

## Governing Documents

- [Project Implementation Roadmap](docs/ChronicCare_Project_Implementation_Roadmap.docx)
- **Frozen Research Protocol v1.0** *(place in `docs/` when archived)*
- [Architecture Decision Records (ADRs)](docs/adr/README.md)
- [Contributing & Workflow Guide](CONTRIBUTING.md)

## Setup Instructions

### Prerequisites
- **Python** 3.11+
- **Node.js** 22+ & `npm`
- **Docker** & **Docker Compose**

### 1. Clone & Environment Configuration
```bash
git clone <repository-url>
cd chronic-care-AI
cp .env.example .env
```

### 2. Start PostgreSQL (`pgvector`)
```bash
docker compose up -d postgres --wait
```
PostgreSQL listens on host port `5433` by default (configurable via `POSTGRES_PORT` in `.env`).

### 3. Backend Setup & Database Migrations
```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload --port 8000
```
- Health check: `http://127.0.0.1:8000/health`
- Version info: `http://127.0.0.1:8000/version`
- API docs: `http://127.0.0.1:8000/docs`

### 4. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
- Doctor Workspace: `http://localhost:5173/doctor`
- Patient Summary: `http://localhost:5173/patient`

### 5. Running Tests & Quality Checks
```bash
# Backend unit & API tests
cd backend && .venv/bin/pytest

# Backend live database & pgvector test (requires running postgres container)
cd backend && RUN_DB_TESTS=1 .venv/bin/pytest tests/integration/test_database.py

# Frontend typecheck, lint, tests, and build
cd frontend && npm run typecheck && npm run lint && npm run test && npm run build
```

### 6. Database Backup & Reset
```bash
# Backup database to SQL file
docker exec chroniccare-postgres pg_dump -U chroniccare -d chroniccare > backup.sql

# Reset database (drop and recreate volume, then re-run migrations)
docker compose down -v
docker compose up -d postgres --wait
cd backend && .venv/bin/alembic upgrade head
```
