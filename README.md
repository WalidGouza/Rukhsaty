# Rukhsaty

Leave, business travel (missions) and expense reimbursements for small and medium companies.
See [docs/vision.md](docs/vision.md) for the product and [AGENTS.md](AGENTS.md) for how the
project is built.

## Run locally

The API and the frontend run directly on your machine. Docker only runs PostgreSQL and
Supabase Auth.

Prerequisites: [Docker Desktop](https://www.docker.com/products/docker-desktop/),
[uv](https://docs.astral.sh/uv/) (it installs Python 3.14 itself) and Node.js 24.

**Once:**

```bash
cp .env.example .env              # then set AUTH_JWT_SECRET and DEMO_PASSWORD
cd backend && uv sync && cd ..
cd frontend && npm ci && cd ..
```

**Each time**, in three terminals:

```bash
# 1. PostgreSQL (localhost:5433), Supabase Auth (localhost:9999) and Mailpit, the test inbox
#    for invitation and reset emails (http://localhost:8025)
docker compose up

# 2. API on http://localhost:8000 (docs: /docs, health: /health), reloads on save
cd backend
uv run --env-file ../.env alembic upgrade head
uv run --env-file ../.env uvicorn app.main:app --reload

# 3. Frontend on http://localhost:5173, reloads on save; /api is proxied to the API
cd frontend
npm run dev
```

Stop with `Ctrl+C`. `docker compose down -v` also deletes the database volume.

## Demo data

Load the synthetic demo organization, its leave data and its demo logins (safe to run again;
it never duplicates):

```bash
cd backend
uv run --env-file ../.env python -m scripts.seed
```

It creates **Atlas Demo SARL**: 4 departments, 20 employees with managers, and one demo
account per role, all with the password from `DEMO_PASSWORD` in `.env`. Leave data: four leave
types (annual at 1.5 days a month, sick, unpaid, exceptional; placeholder values to verify),
Moroccan public holidays for 2026 and 2027 (Islamic dates are estimates), 18-day opening
balances, and a few requests waiting in the manager's inbox. All names and emails
are invented (`.example` is a reserved domain).

| Account | Roles | Employee |
|---|---|---|
| `employee@atlas-demo.example` | employee | Fatima Zahra Ouazzani, Opérations |
| `manager@atlas-demo.example` | employee, manager | Rachid Amrani, head of Opérations |
| `hr@atlas-demo.example` | employee, hr | Karim Berrada, Ressources humaines |
| `finance@atlas-demo.example` | employee, finance | Salma Idrissi, Finance |
| `admin@atlas-demo.example` | employee, admin | Nadia El Fassi, Direction |

Try the leave loop: sign in as `employee@…` and request leave on **Mes congés**, then as
`manager@…` approve or reject it on **Approbations**. `hr@…` also sees every request without
a manager and can cancel approved leave. HR settings (leave types, holidays, rest days,
opening balances) have no screens yet: use the API docs at http://localhost:8000/docs.

## Tests and lint

Integration tests need PostgreSQL running (`docker compose up -d db`) and use their own
`rukhsaty_test` database (`TEST_DATABASE_URL`).

```bash
cd backend
uv run --env-file ../.env pytest -q
uv run ruff check . && uv run ruff format --check .

cd frontend
npm run lint && npm test && npm run build
```

## Project layout

```
backend/    FastAPI app: app/core, app/modules/<module>, migrations/, tests/, scripts/
frontend/   React + TypeScript (Vite): src/app, src/features/<module>, src/shared
docs/       vision, business rules, workflows, architecture, decisions
```
