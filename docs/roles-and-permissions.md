# Roles and permissions

A user can hold several roles (a manager is also an employee). Permissions are checked in the
service layer on every action, never only in the UI. "Team" means employees whose manager is the
current user (direct reports in v1).

| Action | Employee | Manager | HR | Finance | Admin |
|---|---|---|---|---|---|
| See own profile, balances, requests | ✓ | ✓ | ✓ | ✓ | ✓ |
| Create, submit or cancel own requests | ✓ | ✓ | ✓ | ✓ | ✓ |
| See team requests and team calendar | | ✓ team | ✓ all | | |
| Approve or reject leave and missions | | ✓ team | ✓ all (fallback) | | |
| Approve expense claims (manager step) | | ✓ team | | | |
| Approve expenses (finance step), mark as paid, settle missions | | | | ✓ | |
| Adjust leave balances | | | ✓ | | |
| Configure leave types, holidays, policies | | | ✓ | | ✓ |
| Configure expense categories, limits, per diem | | | | ✓ | ✓ |
| Invite, deactivate users and assign roles | | | ✓ (employees) | | ✓ |
| Read audit log | | | ✓ | ✓ (financial) | ✓ |
| Organization settings, SSO (later) | | | | | ✓ |

Rules that always apply: no self-approval (BR-GEN-03), and everything is scoped to the user's
organization (BR-GEN-01).
