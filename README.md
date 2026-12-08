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

Code changes reload automatically in both the API and the frontend. After a dependency change
(`package.json`, `pyproject.toml`), rebuild with `docker compose up --build -V`: `-V` renews the
container's `node_modules` volume, which otherwise keeps the old packages. Stop with `Ctrl+C`, or
`docker compose down` (add `-v` to also delete the database volume).

The API applies database migrations when it starts. Check it with
http://localhost:8000/health.

## Demo data

Load the synthetic demo organization (safe to run again; it never duplicates):

```bash
docker compose exec api python -m scripts.seed
```

It creates **Atlas Demo SARL**: 4 departments, 20 employees with managers, and one demo
account per role. All names and emails are invented (`.example` is a reserved domain).

| Account | Roles | Employee |
|---|---|---|
| `employee@atlas-demo.example` | employee | Fatima Zahra Ouazzani, Opérations |
| `manager@atlas-demo.example` | employee, manager | Rachid Amrani, head of Opérations |
| `hr@atlas-demo.example` | employee, hr | Karim Berrada, Ressources humaines |
| `finance@atlas-demo.example` | employee, finance | Salma Idrissi, Finance |
| `admin@atlas-demo.example` | employee, admin | Nadia El Fassi, Direction |

Logging in with these accounts arrives with authentication (RUK-18); passwords will come from
environment variables, never from the code.

## Work outside Docker

Backend (needs [uv](https://docs.astral.sh/uv/); uv installs Python 3.14 itself). Integration
tests need the compose database (`docker compose up -d db`) and use their own `rukhsaty_test`
database; set `TEST_DATABASE_URL` if you changed the database credentials in `.env`.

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
