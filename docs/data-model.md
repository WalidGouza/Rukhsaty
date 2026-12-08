# Data model (DRAFT, to be designed in detail before v1)

This is a starting list of entities, not a final schema. The detailed ER diagram, columns,
constraints and indexes are designed as a separate step. Agents must not create tables that are not
described here once this document is finalized.

## Conventions
- Primary keys: UUID. Every business table has `organization_id`, `created_at` and `updated_at` (UTC).
- Soft deactivation through `is_active` or a status. No hard deletes except drafts.
- Status columns use the exact statuses from `workflows.md`.
- Money columns: `amount_minor` (integer) and `currency` (ISO 4217).

## Core (v0)
- **organization**: name, email domain(s), timezone, default currency, settings
- **user**: organization, email, status (invited/active/deactivated), auth_user_id (the account
  at the auth provider, decision 0005)
- **revoked_session**: organization, user, session_id, expires_at (logged-out sessions whose
  tokens have not expired yet, decision 0005)
- **employee**: organization, user (nullable), first/last name, department, manager (employee), hire date, status
- **department**: organization, name
- **role_assignment**: user, role
- **invitation**: organization, email, roles, token hash, expires_at, accepted_at
- **audit_log**: organization, actor user, action, entity type, entity id, old value (JSON), new value (JSON), timestamp

## Leave (v1)
- **weekly_rest_day** / organization setting
- **public_holiday**: organization, date, name
- **leave_type**: organization, name, uses_balance, accrual rule, carry-over limit, requires_document, fixed_days_per_event
- **leave_balance_entry** (ledger): employee, leave type, period, kind (opening/accrual/adjustment/carry-over/expiry), days, reason
- **leave_request**: employee, leave type, start date, end date, half-day flags, working days, status, reason, decided_by, decided_at, decision comment
- **delegation**: delegator, delegate, start date, end date

Balances are computed from a **ledger** of entries rather than stored as a single number that gets
overwritten. That keeps every change traceable. Pending and approved requests are subtracted at
read time (BR-LEAVE-05).

## Missions and expenses (v2), to be designed
mission, advance, per_diem_rate, expense_claim, expense_line, expense_category, receipt (file), approval_step.

## Open modelling questions
- Can an employee have more than one manager (matrix teams)? v1 assumes one.
- Balance period: calendar year or hire anniversary? (see open-questions.md)
