# Workflows

Request statuses and their allowed transitions. Any transition not listed here is forbidden and
must be rejected by the service layer. Every transition writes an audit log entry (BR-GEN-02).

## Leave request
```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: employee submits
    DRAFT --> [*]: employee deletes the draft
    SUBMITTED --> APPROVED: manager approves
    SUBMITTED --> REJECTED: manager rejects (comment required)
    SUBMITTED --> CANCELLED: employee cancels
    APPROVED --> CANCELLED: employee cancels before start / HR cancels
    REJECTED --> [*]
    CANCELLED --> [*]
```
- Drafts are the only records that can be hard-deleted, because they were never submitted.
- On SUBMITTED, the days are reserved in the balance (BR-LEAVE-05). On REJECTED or CANCELLED, they are released.

## Mission
```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: employee submits
    SUBMITTED --> APPROVED: manager approves
    SUBMITTED --> REJECTED: manager rejects
    SUBMITTED --> CANCELLED: employee cancels
    APPROVED --> CANCELLED: cancelled before start
    APPROVED --> COMPLETED: end date passed
    COMPLETED --> SETTLED: finance settles (BR-MIS-06)
```
An advance follows its own small flow: REQUESTED → APPROVED (with the mission) → PAID → SETTLED.

## Expense claim
```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: employee submits
    SUBMITTED --> MANAGER_APPROVED: manager approves
    SUBMITTED --> REJECTED: manager rejects
    MANAGER_APPROVED --> FINANCE_APPROVED: finance approves
    MANAGER_APPROVED --> REJECTED: finance rejects
    FINANCE_APPROVED --> PAID: finance marks as paid
    SUBMITTED --> CANCELLED: employee cancels
    REJECTED --> DRAFT: employee reopens to fix and resubmit
```
An extra approval level for large amounts (BR-EXP-06) is inserted between MANAGER_APPROVED and FINANCE_APPROVED.

## Account lifecycle
```mermaid
stateDiagram-v2
    [*] --> INVITED: admin or HR invites
    INVITED --> ACTIVE: user accepts the invite
    INVITED --> EXPIRED: invite not used in time
    ACTIVE --> DEACTIVATED: admin deactivates
    DEACTIVATED --> ACTIVE: admin reactivates
```
