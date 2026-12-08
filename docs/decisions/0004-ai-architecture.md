# 0004: AI architecture principles

- Status: proposed (implemented from v3)
- Date: 2026-12-08

## Context
AI features are planned (document extraction, drafting, policy assistant, approval copilot, agent,
MCP server). They must be safe in an enterprise setting and cheap to develop.

## Decision
1. **LLMs for language, code for rules, custom ML for structured data.** Calculations (working days,
   balances, amounts) are always done by our code, never by a model.
2. **Provider abstraction:** one LLM client interface with a fake (tests/CI), local (Ollama) and
   hosted implementations, chosen by configuration.
3. **AI drafts and flags, humans decide.** AI never submits, approves or pays. Actions return a
   "pending confirmation" that a person confirms in the app.
4. **One tool registry** wraps the existing service functions. The in-app agent and the MCP server
   both use it, with the current user's permissions, and tools are filtered by role.
5. **Every model output is validated** against a schema. When validation fails, the app falls back
   to the normal form.
6. **Every AI action is audit-logged** with the label "via assistant" or "via MCP".
7. **Uploaded content is untrusted data** (prompt injection), never instructions.
8. **Evals in CI:** fixed test sets (e.g. receipts with known values) measure accuracy.
9. **Privacy:** only synthetic data during development. Sensitive fields (e.g. sick-leave reasons)
   are not sent to external models.

## Consequences
- The app works fully without AI, and AI features degrade gracefully.
- Development costs stay near zero (fake and local models). Hosted models are optional.
