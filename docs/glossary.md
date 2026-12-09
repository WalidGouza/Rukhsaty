# Glossary

Use these terms, in English, in code, APIs and the database. The French and Arabic terms appear in
the UI and help with domain research.

| Term (code) | FR / AR | Meaning |
|---|---|---|
| Organization | Entreprise | A company using Rukhsaty. Each organization's data is fully isolated (a tenant). |
| User | Utilisateur | A login account. Belongs to one organization. Can be invited, active or deactivated. |
| Employee | Salarié | An HR record (name, manager, department, hire date, balances). Linked to at most one user. |
| Manager | Responsable | The employee who approves another employee's requests. Each employee has at most one. |
| Department | Département | Functional grouping (Finance, IT…), used for reporting and coverage. Separate from the reporting line: a team can span departments. |
| Team | Équipe | Employees who share the same manager. A manager's team is their direct reports; an employee's team is their colleagues with the same manager. Not the same as a department. |
| Role | Rôle | A set of permissions: employee, manager, hr, finance, admin (see roles-and-permissions.md). |
| Leave | Congé / رخصة | Time off work, counted in days. No money involved. |
| Leave type | Type de congé | Category of leave: annual, sick, unpaid, exceptional (marriage, birth, bereavement…). Configured per organization. |
| Leave balance | Solde de congé | Days available for a leave type in a period, after accruals and approved leave. |
| Accrual | Acquisition | Days earned over time, e.g. per month worked. |
| Carry-over | Report | Unused days moved to the next period, possibly with a limit. |
| Working day | Jour ouvrable | A day that counts as leave: not a weekly rest day and not a public holiday. |
| Public holiday | Jour férié | Non-working day in the organization's holiday calendar. |
| Leave request | Demande de congé | Request for leave on a date range. Follows the leave workflow. |
| Mission | Ordre de mission / Déplacement professionnel | Business travel ordered or approved by the company. The employee is away for work, which is **not** leave. |
| Advance | Avance sur frais | Money given to the employee before a mission, settled against the expense claim afterwards. |
| Per diem | Indemnité journalière | Fixed daily allowance during a mission (meals, lodging), instead of or alongside receipts. |
| Expense | Frais / Note de frais | Money an employee spent for work and is owed back. |
| Expense claim | Note de frais | A group of expense lines submitted together, standalone or linked to a mission. |
| Expense line | Ligne de frais | One expense: date, category, amount, currency, receipt. |
| Receipt | Justificatif | Proof of an expense (photo, PDF, email). |
| Settlement | Régularisation | Final balance of a mission: claim total minus advance, paid to or reimbursed by the employee. |
| Approval | Validation | A decision (approve or reject) by an authorized person at a workflow step. |
| Delegate | Délégataire | Someone who approves in place of an absent manager. |
| Audit log | Journal d'audit | Append-only record of every state change and sensitive action. |
| Draft | Brouillon | A request saved but not submitted. Visible only to its owner. |
