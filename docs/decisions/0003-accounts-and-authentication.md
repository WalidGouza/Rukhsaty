# 0003: Accounts and authentication

- Status: proposed
- Date: 2026-12-08

## Context
Companies want accounts tied to the company, not to the employee: immediate offboarding, data
ownership, their own security rules. Many Moroccan SMEs use Google Workspace or Microsoft 365, but
some small ones have no business email at all.

## Decision
- **v1: invite-only.** No public sign-up. An admin or HR invites employees by email, and the invite
  link lets them set a password. The organization stores its email domain(s). Invites outside the
  domain are allowed but shown with a warning, as a fallback for companies without business email.
- **Deactivation, never deletion** (BR-GEN-05). Deactivation takes effect immediately.
- **Employee and user are separate records:** an employee can exist without an account, and their
  history stays after the account is deactivated.
- **v4: SSO** with Google Workspace and Microsoft 365 (OIDC), domain verification by DNS record,
  just-in-time account creation for verified domains, and an option to require SSO.
- **Don't build cryptography or token handling from scratch.** Use a proven library or an identity
  provider with OIDC support (candidates: Keycloak, Supabase Auth, Auth0). The final choice is made
  in v0. The same provider will issue the OAuth tokens for the MCP server later.

## Consequences
- Works for both a 10-person company on Gmail and a larger one with Microsoft 365.
- Choosing an OIDC-capable provider early avoids rewriting auth when SSO and MCP arrive.
