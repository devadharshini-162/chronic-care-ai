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

> **Status**: Repository foundation (`S01-T01`). Backend, frontend, and database skeletons will be added in subsequent Sprint 1 tasks (`S01-T02` through `S01-T05`).

```bash
git clone <repository-url>
cd chronic-care-AI
```
