# Rukhsaty

Leave, business travel (missions) and expense reimbursements for small and medium companies.
See [docs/vision.md](docs/vision.md) for the product and [AGENTS.md](AGENTS.md) for how the
project is built.

## Run locally

Prerequisite: [Docker Desktop](https://www.docker.com/products/docker-desktop/) (or Docker Engine
with Compose v2).

```bash
docker compose up --build
```

| Service | URL |
|---|---|
| Frontend (Vite dev server) | http://localhost:5173 |
| API | http://localhost:8000 (interactive docs: http://localhost:8000/docs) |
| PostgreSQL | `localhost:5433`, user / password / database `rukhsaty` |

The stack works without any configuration. To change ports or credentials, copy `.env.example`
to `.env` and edit it. Never commit `.env`.

Code changes reload automatically in both the API and the frontend. Stop with `Ctrl+C`, or
`docker compose down` (add `-v` to also delete the database volume).

## Work outside Docker

Backend (needs [uv](https://docs.astral.sh/uv/); uv installs Python 3.14 itself):

```bash
cd backend
uv sync
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
```

Frontend (needs Node.js 24):

```bash
cd frontend
npm ci
npm run lint
npm run build
```

## Project layout

```
backend/    FastAPI app: app/core, app/modules/<module>, migrations/, tests/, scripts/
frontend/   React + TypeScript (Vite): src/app, src/features/<module>, src/shared
docs/       vision, business rules, workflows, architecture, decisions
```
