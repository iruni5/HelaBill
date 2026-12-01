# ADR 0001: Modular monolith

**Status:** accepted (blueprint §2) · **Date:** 2026-11-29

## Decision
One FastAPI service with separate modules (`documents`, `ocr`, `extraction`, `analytics`,
`assistant`, `rag`, `jobs`), one React app, and Postgres as the only data store. The tariff
engine is a separate pure-Python package (`packages/tariff_engine`) with no web, DB or AI imports.

## Why
A few dozen users on free hosting: one process is cheaper, easier to test and easier to reason
about than services. Background work uses the Postgres `jobs` table (`FOR UPDATE SKIP LOCKED`)
inside the API process, so no Redis or Celery is needed and jobs survive restarts.

## Consequences
Routers contain no SQL or business logic. Services hold the use cases, and repositories scope
every query by `user_id`. Heavy OCR runs in a worker thread, one job at a time.
