# Architecture

## Style
A **modular monolith**: one backend, one database and one deployment, split internally into modules
with clear boundaries (decision 0001). Modules talk to each other through their **service**
functions, never by querying another module's tables directly.

## Planned layout
```
backend/
  app/
    main.py                 FastAPI app, router registration
    core/                   config (APP_ENV), database session, security, errors, i18n
    modules/
      accounts/             invitations, password resets, roles, deactivation (spans auth, employees, leave)
      auth/                 login, sessions/tokens
      organizations/        organization, settings, holidays
      employees/            employees, departments, managers, roles
      delegations/          who approves in place of an absent manager
      leave/                leave types, balances, leave requests  ← reference module
      notifications/        what a user should know; other modules call notify()
      missions/             missions, advances, per diem, settlement   (v2)
      expenses/             claims, lines, receipts, categories        (v2)
      audit/                append-only audit log
      ai/                   LLM client, prompts, tool registry, agent  (v3+)
    <module>/ contains:
      models.py             SQLAlchemy models
      schemas.py            Pydantic request/response models
      repository.py         database access only, always filtered by organization_id
      service.py            business rules, permission checks, workflow transitions, audit calls
      router.py             HTTP endpoints: validate input → call service → return schema
  migrations/               Alembic
  tests/
    unit/                   business rules, no database (fast)
    integration/            service + repository against a real PostgreSQL test database
    api/                    endpoint tests incl. permissions per role
  scripts/seed.py           synthetic demo data generator
frontend/
  src/
    app/                    routing, layout, auth context
    features/<module>/      pages, components, API hooks per module
    shared/                 UI components, API client, i18n, utilities
docs/                       this documentation
```

## Request flow
`router` (parse and validate) → `service` (permissions → business rules → state transition →
repository → audit entry, all in **one transaction**) → `schema` response.

## Cross-cutting decisions
- **Multi-tenancy:** every business table has `organization_id`. Repositories always filter by the
  current user's organization. One test per module checks that cross-organization access fails.
- **Workflow transitions:** each request type defines its allowed transitions in one place (a
  table or dict in its service), matching `workflows.md`. Invalid transitions raise a domain error.
- **Errors:** domain errors (e.g. `InsufficientBalance`, `InvalidTransition`, `Forbidden`) map to
  HTTP 4xx in one central handler, with a stable error code the frontend can translate.
- **Configuration:** `APP_ENV` = `dev` | `test` | `prod`. Anything else is rejected at startup.
  Secrets come from environment variables only.
- **Time:** timestamps are stored in UTC. Business dates use the `date` type. The organization's
  timezone (default Africa/Casablanca) is used to decide what "today" means.
- **Money:** integer minor units plus an ISO currency code (BR-EXP-01).
- **i18n:** French first, then Arabic (RTL) and English. No hard-coded UI text.

## Built-in room for AI (v3+, decision 0004)
The service layer is designed so that an AI agent can later call the **same** service functions as
the API, with the same permission checks. Keep services free of HTTP details (no `Request`
objects) so they can be called from a router, a background job, the agent or an MCP server alike.
