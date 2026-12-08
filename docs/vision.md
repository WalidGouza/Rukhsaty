# Vision

## Problem
In many small and medium companies, leave, business travel and expense reimbursements are handled
through emails, messaging apps, paper forms and spreadsheets. As a result:
- Employees don't know their remaining leave balance or where their request stands.
- Requests get lost or delayed in inboxes, with no reminders and no clear approver.
- HR calculates balances by hand, so mistakes and disputes happen.
- Managers can't see who is absent or travelling when they approve a request.
- Finance collects receipts manually at month-end. Duplicates and missing receipts slip through.
- When a dispute or audit happens, nobody can prove who approved what, and when.

## Solution
**Rukhsaty** ("my leave" in Arabic) is one web app where employees submit leave, mission and expense
requests, the right people approve them through defined workflows, balances and reimbursements are
calculated automatically, and every action is recorded.

## Users (stakeholders)
| Role | Goal |
|---|---|
| Employee | Request leave, missions and reimbursements quickly, and see balances and status |
| Manager | Approve the team's requests quickly while keeping the team covered |
| HR | Correct balances, consistent application of company policy, absence reporting |
| Finance | Correct reimbursements and advances, clean monthly exports |
| Admin | Manage the organization, users, roles and settings |
| Auditor (later) | Read-only access to the audit trail and reports |

## Goals
1. A request goes from submission to decision without leaving the app.
2. Balances, working days and reimbursement amounts are calculated by the system, never by hand.
3. Every decision is traceable: who, what, when, why.
4. Each organization can configure its own policies (leave types, allowances, limits, holidays).
5. AI assistance (later) saves time and keeps people in control: AI drafts and flags, humans decide.

## Out of scope
- Payroll calculation and payslips
- Attendance and time tracking (clock-in, timesheets)
- Recruitment, performance reviews, training management
- Real payments and bank transfers (finance only *marks* items as paid)
- Native mobile apps (the web app is responsive)

## Context and constraints
- First market: Moroccan SMEs. Currency MAD; French as the main UI language, then Arabic (RTL)
  and English. Moroccan public holidays.
- Some small companies don't have business email addresses (see decision 0003).
- Portfolio project built by one developer with an AI coding agent. Every change is reviewed by
  the developer, and all data is synthetic.
