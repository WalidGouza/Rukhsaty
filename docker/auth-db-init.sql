-- Prepares plain PostgreSQL for the Supabase Auth server (supabase/gotrue), which normally runs
-- on Supabase's own Postgres image. Idempotent: runs on every `docker compose up`.

-- Auth's migrations grant read access to a role named "postgres"
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'postgres') THEN
    CREATE ROLE postgres NOLOGIN;
  END IF;
END
$$;

-- Auth keeps all of its tables in this schema; our app tables stay in "public"
CREATE SCHEMA IF NOT EXISTS auth;
