# Rukhsaty: guide for AI coding agents

Rukhsaty is a web platform for small and medium companies (first market: Morocco) to manage
**leave**, **business travel (missions)** and **expense reimbursements**, with approval workflows,
role-based access, an audit trail and, later, AI assistants.

This file is the entry point. Read it fully before any task, then read the docs it points to.

## Read before working
| Always | When relevant |
|---|---|
| `docs/vision.md`: problem, users, scope, out of scope | `docs/workflows.md`: state machines for every request type |
| `docs/glossary.md`: domain vocabulary; use these exact terms in code | `docs/roles-and-permissions.md`: who can do what |
| `docs/business-rules.md`: numbered rules (BR-xx) | `docs/data-model.md`: entities and relations |
| `docs/architecture.md`: layers, modules, where code goes | `docs/decisions/`: why things are the way they are |
| | `docs/design/README.md` + `docs/design/tokens.css` + `docs/design/screenshots/`: required for any UI work |
| `docs/roadmap.md`: what belongs to which version | `docs/ticket-template.md`: what a ticket contains |

If the docs and a ticket disagree, or a ticket is ambiguous, **stop and ask**. Never guess
business behaviour, and never edit `docs/business-rules.md` or `docs/decisions/` on your own:
propose the change and wait for approval.

## Stack (see docs/decisions/0002-tech-stack.md)
- Backend: Python 3.14 (managed with uv), FastAPI, SQLAlchemy 2.x, Alembic, Pydantic v2, pytest, ruff
- Frontend: React + TypeScript (Vite). For any UI or design work, follow the Apple design approach
  (Claude: use the `/apple-design` skill, see CLAUDE.md).
- UI must match `docs/design/` (spec, screenshots in light and dark). All colours come from `docs/design/tokens.css`
  variables; never hard-code a hex value. Every screen supports light and dark mode.
- Database: PostgreSQL
- Local dev: Docker Compose. CI/CD: GitHub Actions

## Architecture in one paragraph
Modular monolith. Each business area is a module (`auth`, `organizations`, `employees`, `leave`,
`missions`, `expenses`, `audit`, later `ai`). Inside a module: **router → service → repository**.
All business logic and all permission checks live in the **service layer**. Routers only parse
input and call services. The frontend never enforces rules on its own; it only reflects what
the API allows. Follow the structure of the first finished module (`leave`) when adding new ones.

## Commands
> Keep these accurate. Docker is for deployment and local services only: in dev, the API and
> the frontend run directly. Backend uses uv; run backend commands from `backend/`, with
> `--env-file ../.env` (copy `.env.example` to `.env` first).
- Local services (PostgreSQL :5433, Supabase Auth :9999): `docker compose up`
- Run the API (:8000): `cd backend && uv run --env-file ../.env uvicorn app.main:app --reload`
- Run the frontend (:5173, proxies `/api` to the API): `cd frontend && npm run dev`
- Apply migrations: `cd backend && uv run --env-file ../.env alembic upgrade head`
- Seed demo data and logins: `cd backend && uv run --env-file ../.env python -m scripts.seed`
- Monthly leave accrual, to schedule on the 1st of each month (last month; safe to run again):
  `cd backend && uv run --env-file ../.env python -m scripts.accrue`
- Monthly deletion of old supporting documents, to schedule on the 1st of each month (decision 0006;
  safe to run again): `cd backend && uv run --env-file ../.env python -m scripts.purge_documents`
- Backend tests: `cd backend && uv run --env-file ../.env pytest -q`
- Backend lint/format: `cd backend && uv run ruff check . && uv run ruff format --check .`
- Add a backend dependency: `cd backend && uv add <package>` (`--dev` for dev-only)
- Frontend lint / build: `cd frontend && npm run lint && npm run build`
- New migration: `cd backend && uv run --env-file ../.env alembic revision --autogenerate -m "<message>"`
  (review the generated file).
- Integration tests need PostgreSQL running (`docker compose up -d db`); they use a separate
  `rukhsaty_test` database (`TEST_DATABASE_URL`).
- Frontend tests (Vitest): `cd frontend && npm test`
- CI (`.github/workflows/ci.yml`) runs all of the above on every pull request and push to main.

## How to work on a ticket
1. Read the Jira ticket, every BR-xx it references and the related docs.
2. **Propose a plan first** (files to create or change, tests to write) and wait for approval.
3. Work on the branch the developer has checked out (naming: `feat/<JIRA-KEY>-short-name`,
   `fix/`, `chore/`, `docs/`). Create the branch locally only if asked.
4. Write tests from the acceptance criteria **first**, then the code. Run all tests and lint.
5. **Never commit, push or open pull requests.** Leave all changes uncommitted for the developer to
   review. Finish by giving a summary (what changed, how it was tested, open questions) and a
   suggested Conventional Commit message with the ticket key, e.g.
   `feat(leave): submit leave request [RUK-35]`. The developer commits, pushes and opens the PR.

## Non-negotiable rules
- **Never run `git commit`, `git push`, or anything that writes to GitHub** (no PRs, no
  comments, no releases, no branch or tag pushes). The developer does all of that.
- Implement **only** what the ticket's acceptance criteria require. No extra features, no
  speculative refactors. Note ideas in your summary instead.
- Every business rule you implement gets at least one test named after it,
  e.g. `test_br_leave_01_counts_working_days_only`.
- Every state change of a request writes an audit log entry (who, what, when, old → new).
- Approved or paid records are never edited or deleted. They are cancelled or reversed.
- Users and employees are **deactivated, never deleted**.
- Every query is scoped to the current user's organization. Never return another
  organization's data. Test this.
- Schema changes only through Alembic migrations. Never edit an applied migration.
- Money: store as integer minor units (centimes) plus currency code. Never use floats.
- Dates: leave and missions use dates (no time); timestamps are stored in UTC.
- Never commit secrets or `.env` files. Use `.env.example` with placeholder values.
- No new dependency without saying why in your summary.
- Data used in tests, seeds and demos is synthetic. Never put real personal data in the repo.

## Definition of done
Acceptance criteria met · tests written and passing · lint clean · migrations included ·
docs updated if behaviour changed · changes left uncommitted with a summary and a
suggested commit message for the developer.
