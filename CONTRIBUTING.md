# Contributing to ChronicCare

## Governing Rules

1. **Roadmap & Protocol as Source of Truth**: All implementation must align with `docs/ChronicCare_Project_Implementation_Roadmap.docx` and **Frozen Research Protocol v1.0**.
2. **No Silent Protocol Changes**: Do not alter research methodology, guideline versions, benchmark labels, model settings, or evaluation rules. If a task reveals a protocol-level issue, stop, document the evidence, and open a dated amendment proposal.
3. **Traceability**: Create one issue per task group or independently testable subtask, keeping roadmap IDs (e.g., `S01-T01`) in issue titles or labels.

## Branching Workflow

- `main`: Protected baseline branch; reflects verified, reviewed increments.
- `development`: Integration branch for completed feature branches.
- Feature branches: Branch from `development` (or `main` during initial bootstrap) using the format `<issue-id>-<short-description>` (e.g., `S01-T02-backend-skeleton`).

## Pull Request Process

1. Ensure all relevant unit, integration, contract, and lint/type checks pass.
2. Complete the [Pull Request Template](.github/PULL_REQUEST_TEMPLATE.md), including protocol impact assessment and verification evidence.
3. Record any architectural decisions in `docs/adr/` using [the ADR template](docs/adr/0000-template.md).
