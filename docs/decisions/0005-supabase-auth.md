# 0005: Supabase Auth for login, behind our API

- Status: proposed
- Date: 2026-12-08

## Context
Decision 0003 asks for a proven, OIDC-capable identity provider instead of home-made password and
token handling, chosen in v0. RUK-18 needs email + password login, logout that takes effect
immediately, refusal of deactivated users and rate-limited attempts. Later: invitations (v1), SSO
with Google Workspace / Microsoft 365 and OAuth for the MCP server (v4).

## Options considered
1. Keycloak: complete, but heavy to run and operate for one developer.
2. Auth0: hosted only, no local/offline development, paid beyond the free tier.
3. Supabase Auth (GoTrue): open source, runs as one container locally and in CI, also offered
   hosted; supports SAML/OIDC SSO and an admin API for invites.
4. A Python library (e.g. FastAPI Users): we would own password storage and token revocation.

## Decision
Supabase Auth (option 3).
- **Local and CI:** the `supabase/gotrue` container in Docker Compose, using our PostgreSQL in its
  own `auth` schema. `docker/auth-db-init.sql` creates the role and schema it expects.
- **The browser never talks to Supabase Auth.** Our API exposes `POST /auth/login` and
  `POST /auth/logout`, calls Supabase Auth, and keeps the access token in an `HttpOnly`,
  `SameSite=Lax` cookie (`Secure` in prod).
- **Every authenticated request** checks the token's signature and expiry (HS256, shared secret
  `AUTH_JWT_SECRET`), that its session is not in `revoked_session`, and that our `user` is active.
- **Our `user` table links to the auth account** through `auth_user_id`. Roles, organization and
  status stay in our database; Supabase Auth only knows credentials.
- **Rate limiting** of login attempts is done in our API, per client IP and email (in memory for
  now, see the `shortcut:` comment).

## Consequences
- Passwords are hashed (bcrypt) and stored by Supabase Auth; we never see a stored password.
- Logout is immediate even though Supabase access tokens live until they expire (1 hour).
- No refresh tokens are kept: a session lasts one hour, then the user logs in again. Revisit when
  users complain.
- For the hosted demo (RUK-21): a hosted Supabase project or the same container. Hosted projects
  sign tokens with asymmetric keys; then the API must verify with the project's JWKS instead of
  the shared secret.
- SSO (v4) and invitations (v1) use Supabase Auth's admin and SSO APIs through the same module.
