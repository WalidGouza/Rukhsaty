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
  at the auth provider, decision 0005), sessions_valid_from (tokens issued up to then are refused:
  password reset, deactivation)
- **revoked_session**: organization, user, session_id, expires_at (logged-out sessions whose
  tokens have not expired yet, decision 0005)
- **employee**: organization, user (nullable), first/last name, job title (nullable), department, manager (employee), hire date, status
- **department**: organization, name (unique per organization), archived (never deleted; archived only once no active employee is in it), max_absent (people absent on one day before approvers are warned, BR-LEAVE-12; empty: no warning)
- **role_assignment**: user, role
- **account_link**: organization, user, purpose (invitation/password_reset), token hash, expires_at, used_at. Single use; an invitation's email and roles live on the user it creates (status invited)
- **notification**: organization, user (who it is for), kind, entity id (such as the leave request), data (JSON: what to show, as it was then), read_at. Saved in the same transaction as the change it tells about (RUK-43)
- **audit_log**: organization, actor user, action, entity type, entity id, old value (JSON), new value (JSON), timestamp (`created_at`). Append-only: a database trigger refuses UPDATE and DELETE (BR-GEN-02)

## Leave (v1)
- **weekly rest days**: `organization.settings.weekly_rest_days`, ISO weekdays (default Saturday and Sunday)
- **public_holiday**: organization, date, name, days (consecutive days off, 0 = not observed), series (the same holiday across years; empty = once only), estimated (religious date not confirmed yet). Moroccan defaults are filled in year by year from `organizations/holidays.py`
- **leave_type**: organization, name, uses_balance, is_annual (the legal annual leave, at most one active per organization), accrual_days_per_month, carry_over_limit, half_days_allowed, requires_document, document_above_days (needed only above this many working days; empty = always, BR-LEAVE-09), fixed_days_per_event, backdating_limit_days, archived (types are archived, never deleted), to_verify (default type whose placeholder values HR has not confirmed yet)
- **leave_balance_entry** (ledger): employee, leave type, period (calendar year until Q2 is answered), kind (opening/accrual/seniority/adjustment; carry_over and expiry are not used, as balances run on from year to year), days, reason, accrual_month (one accrual and one seniority entry per month), created_by
- **leave_request**: employee, leave type, start date, end date, half-day flags (start_half = starts in the afternoon, end_half = ends at noon), working days (to the half day, fixed at submission), status, reason, approver (fixed at submission, BR-GEN-07; empty means HR), decided_by, decided_at, decision comment
- **leave_document**: leave request (one per request), content_type, content (the file itself). Deleted 12 months after the leave ends (decision 0006)
- **delegation**: organization, manager (employee), delegate (employee), start date, end date, cancelled (never deleted). Read when a request is decided: the request keeps its approver, so it goes back to them once the dates are over

Balances are computed from a **ledger** of entries rather than stored as a single number that gets
overwritten. That keeps every change traceable. Pending and approved requests are subtracted at
read time (BR-LEAVE-05).

## Missions and expenses (v2), to be designed
mission, advance, per_diem_rate, expense_claim, expense_line, expense_category, receipt (file), approval_step.

## Open modelling questions
- Can an employee have more than one manager (matrix teams)? v1 assumes one.
- Balance period: calendar year or hire anniversary? (see open-questions.md)
