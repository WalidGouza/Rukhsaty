# Roles and permissions

A user can hold several roles (a manager is also an employee). Permissions are checked in the
service layer on every action, never only in the UI. "Team" is defined in the glossary: for a
manager, their direct reports (indirect reports are out of scope in v1).

| Action | Employee | Manager | HR | Finance | Admin |
|---|---|---|---|---|---|
| See own profile, balances, requests | ✓ | ✓ | ✓ | ✓ | ✓ |
| Create, submit or cancel own requests | ✓ | ✓ | ✓ | ✓ | ✓ |
| Add, replace or remove a supporting document on own draft (RUK-52) | ✓ | ✓ | ✓ | ✓ | ✓ |
| Open a supporting document: one's own, or anyone's for HR once submitted (decision 0006) | own | own | ✓ all | own | own |
| See team requests and team calendar | | ✓ team | ✓ all | | |
| Approve or reject leave and missions | | ✓ team | ✓ all (fallback) | | |
| Delegate approvals (RUK-40) | | ✓ their own | ✓ anyone's | | |
| Decide a manager's requests as their delegate, for the dates chosen | ✓ | ✓ | ✓ | ✓ | ✓ |
| Set a department's maximum absences (RUK-41) | | | ✓ | | |
| Print the annual leave register (RUK-51) | | | ✓ | | |
| Approve expense claims (manager step) | | ✓ team | | | |
| Approve expenses (finance step), mark as paid, settle missions | | | | ✓ | |
| Adjust leave balances | | | ✓ | | |
| Configure leave types, holidays, policies | | | ✓ | | ✓ |
| Configure expense categories, limits, per diem | | | | ✓ | ✓ |
| Manage departments and employee records | | | ✓ | | ✓ |
| Invite, deactivate users and assign roles | | | ✓ (employees) | | ✓ |
| Read and mark own notifications (RUK-43) | ✓ | ✓ | ✓ | ✓ | ✓ |
| Read audit log | | | ✓ | ✓ (financial) | ✓ |
| Organization settings, SSO (later) | | | | | ✓ |

Rules that always apply: no self-approval (BR-GEN-03), and everything is scoped to the user's
organization (BR-GEN-01).

## Home dashboard (RUK-48)
What each role sees of other people on the dashboard. Filtering happens in the API: the frontend
never receives more.

| Dashboard data | Employee | Manager | HR | Finance | Admin |
|---|---|---|---|---|---|
| My manager and my team (colleagues sharing my manager), approved absences only, no leave type | ✓ | ✓ | ✓ | ✓ | ✓ |
| My direct reports: status, leave type, pending requests, available balance, my pending count | | ✓ | | | |
| Organization directory and org chart (department, manager, job title), who is away today | | | ✓ | | ✓ |
| Everyone's leave types and pending requests | | | ✓ | | |

Admin sees approved absences without the leave type. Finance gets the employee view only.
Deactivated people are hidden by default (BR-GEN-05).
