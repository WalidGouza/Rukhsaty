# Ticket template

Use this structure for every Jira story so humans and agents work from the same information.

```
Title: <short, user-facing outcome>   e.g. "Employee submits a leave request"

Story
As a <role>, I want <capability> so that <benefit>.

Acceptance criteria (Given / When / Then; include the error cases)
1. Given ..., when ..., then ...
2. Given ..., when ..., then ...

Business rules: BR-xx, BR-yy
Permissions: who can do it (see roles-and-permissions.md)
Out of scope: what this ticket must NOT do (and the ticket that will)
Depends on: <ticket keys>
Notes / links: docs sections, wireframe, decisions
```

## Definition of ready
Acceptance criteria cover success and errors · business rules referenced and `agreed` ·
dependencies done · no open question left in the ticket.

## Definition of done
See AGENTS.md.
