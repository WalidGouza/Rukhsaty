# Roadmap

Only the next version is detailed into tickets. Later versions stay as epics until we get there.

## v0: walking skeleton
Goal: the full path from code to production works, with almost no features.
- Repo structure as in `architecture.md`, Docker Compose (API + PostgreSQL + frontend)
- `APP_ENV` configuration, health endpoint, Alembic set up
- Organization + user + employee models, invite-only login for one seeded organization
- One page: "My profile" showing data from the API
- Test setup (unit + integration with PostgreSQL), lint, CI on every PR, deployment of a live demo
- Seed script with synthetic data and demo accounts per role

## v1: leave
- Organization settings: weekly rest days, public holidays, leave types
- Balances: opening balance, monthly accrual, manual HR adjustment
- Leave request workflow (draft → submit → approve/reject → cancel), working-day calculation
- Manager approval inbox, team calendar, coverage warning
- Notifications (in-app first, email later in v1)
- Audit log viewer for HR/admin
- User invitations and deactivation; roles

## v2: missions and expenses
- Mission orders, advances, per diem, settlement
- Expense claims (standalone or linked to a mission), receipts upload, categories and limits
- Manager and finance approval steps, mark as paid
- CSV/PDF exports, basic dashboards

## v3: AI assistance
- LLM client abstraction (fake / local / hosted), prompt files, output validation, evals in CI
- Document extraction from receipts and invoices (photo, PDF)
- Drafting requests from plain language
- Policy assistant (RAG over the organization's policy documents, with citations)
- Approval copilot: summary and flags (coverage, limits, duplicates)
- Expense categorizer and anomaly detection (custom ML on synthetic data)

## v4: agent, integrations and enterprise
- In-app agent with role-filtered tools and confirmation for actions
- MCP server exposing the same tools (OAuth per user)
- SSO with Google Workspace and Microsoft 365, domain verification, just-in-time accounts
- Multi-organization (multi-tenant) onboarding, Arabic RTL and English UI
