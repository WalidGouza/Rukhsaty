# 0001: Modular monolith

- Status: accepted
- Date: 2026-12-08

## Context
One developer, a portfolio project, limited hosting budget. The domain has clear areas (leave,
missions, expenses, audit, later AI), but they share users, employees and transactions.

## Options considered
1. Microservices, one per area
2. A monolith with no internal structure
3. A modular monolith: one deployable app, with modules communicating through service functions

## Decision
A modular monolith (option 3).

## Consequences
- Simple to run, test and deploy. Cross-module operations stay in one database transaction.
- Module boundaries must be respected by discipline: no direct access to another module's tables.
- A module could be extracted later if needed (the AI/ML part is the most likely candidate).
