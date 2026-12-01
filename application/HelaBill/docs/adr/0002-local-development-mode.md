# ADR 0002: Local development mode (no Supabase needed)

**Status:** accepted · **Date:** 2026-11-29

## Context
The blueprint uses Supabase for Auth, Postgres and Storage. At build time no Supabase project or
keys existed, and the user asked for a locally runnable app with a clearly labelled development
mode instead of fake integrations.

## Decision
- **Database:** Postgres 16 + pgvector in Docker (`docker-compose.yml`, port 5433). Migration 0001
  creates a minimal `auth.users` table only when Supabase's is absent, so foreign keys, cascades
  and the profile trigger behave the same in both environments.
- **Auth:** `AUTH_MODE=local` enables `/api/v1/dev-auth/register|login`, which issue HS256 JWTs.
  Passwords are hashed with scrypt. The same `get_current_user` dependency verifies these tokens or
  Supabase JWKS tokens, so every route behaves the same. Settings refuse `AUTH_MODE=local` when
  `APP_ENV=production`. The frontend shows a "Development mode" badge.
- **Storage:** `STORAGE_BACKEND=local` writes to `backend/var/storage` (git-ignored) and serves
  expiring HMAC-signed links. `SupabaseStorage` implements the same interface over the Storage REST API.

## Consequences
The local paths are tested end-to-end. The Supabase paths (JWKS verification, Storage REST,
admin user deletion) are implemented but **unverified** until a project is configured
(see README "Switching to Supabase").
