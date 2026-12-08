# 0002: Tech stack

- Status: proposed
- Date: 2026-12-08

## Context
The developer already knows FastAPI, React/TypeScript and PostgreSQL (Outfitly project). The domain
needs strong relational integrity, transactions and, later, vector search for the policy assistant.

## Decision
- Backend: Python 3.12, FastAPI, SQLAlchemy 2.x, Alembic, Pydantic v2, pytest, ruff
- Frontend: React + TypeScript with Vite
- Database: PostgreSQL (pgvector added in v3 for the policy assistant)
- Local dev: Docker Compose. CI/CD: GitHub Actions
- Hosting: to decide in v0 (free tiers are acceptable for the demo)

## Consequences
- Fast start, thanks to familiar tools and the patterns reused from Outfitly.
- Python makes the AI and ML parts (v3) natural to add in the same codebase.
- Less "corporate" than Java/Spring or .NET. That's acceptable: the enterprise value comes from the
  domain design, workflows and security, not from the language.
