# HelaBill — instructions for Claude Code

## What this is
HelaBill is a responsive, mobile-first web app that helps Sri Lankan domestic electricity
consumers understand, check and track their bills: upload (PDF/JPG/PNG) → extract → user
confirms → deterministic tariff calculation → analytics → AI assistant with cited answers.
Full specification: docs/BLUEPRINT.md (sections referenced as §n below). It wins over
anything you assume. If the blueprint is silent or ambiguous, ask; do not invent.

## Absolute rules (never break)
1. Money is computed ONLY by packages/tariff_engine using Decimal built from strings.
   No float for money anywhere (backend, frontend, DB). Money crosses the API as strings.
2. Gemini/LLMs never produce, estimate or round a payable amount. The assistant gets numbers
   only from tools; the numeric guard (§7) must stay on.
3. Never invent tariff rates, block edges, levies or billing rules. Values come from
   data/tariffs/*.yaml transcribed from PUCSL PDFs and marked verified by the user.
   Unknown rules are policies flagged UNVERIFIED (§6) and produce is_estimate=true.
4. Never treat uncertain extraction as fact. Nothing is calculated before user confirmation.
5. Stay inside application/HelaBill/. Do not create, edit or delete anything in the parent
   repo folders (documents, experiments, reports, screenshots, system-design).
   Exception: root .github/workflows/helabill-*.yml, ONLY after the user approves.
6. No nested git repos. Work on branch feature/helabill. Never push to main. Never force-push.
   Commit only when the user asks; small commits with clear messages.
7. Secrets live in .env files that are git-ignored. Never print, log, commit or hard-code keys.
   The frontend may hold only VITE_SUPABASE_URL, VITE_SUPABASE_PUBLISHABLE_KEY, VITE_API_BASE_URL.
8. Every data query is scoped by the user_id from the verified JWT. Other users' resources → 404.
9. Do not add services, frameworks or paid dependencies not in the blueprint without asking.
10. Do not claim something works until its tests pass; report failures honestly.

## Confirmed stack
Frontend: React 19 + TypeScript + Vite, Tailwind v4 with CSS-variable tokens (§8),
shadcn/ui (restyled), TanStack Query, React Router, React Hook Form + Zod, Recharts,
react-i18next (en/si/ta), supabase-js (auth only), Vitest + RTL, Playwright.
Backend: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 async + asyncpg, Alembic, PyJWT
(JWKS), PyMuPDF (or pypdfium2 if repo private), pytesseract + Tesseract 5 (eng+sin+tam),
opencv-python-headless, Pillow, google-genai, pgvector, uv, Ruff, mypy, pytest, Hypothesis.
Platform: Supabase (Postgres + pgvector, Auth with publishable/secret keys, private Storage),
Render free (Docker) for the API, Cloudflare Pages or Vercel for the frontend.
Not used (decided): LlamaIndex, Sentence Transformers, Redis/Celery, Google Translate widget.

## Architecture (§2)
Modular monolith. Layers: api (routers, schemas) → services (use cases) → domain/engine
(pure) → repositories (DB) ; integrations (Gemini, Storage) behind interfaces.
Routers contain no business logic or SQL. tariff_engine imports nothing from the app.
Long work = jobs table + in-process runner (FOR UPDATE SKIP LOCKED), one job at a time.
DB via Supabase SESSION POOLER URL (direct connection is IPv6-only). Pool size ≤ 5.

## Data, API, UI
- Schema: §3 (implement migration 0001 exactly; RLS enabled on every public table, no client
  policies). Calculations are immutable.
- API: §4 (paths, codes, error body {error:{code,message,details,request_id}}).
- Pipeline: §5 (per-page text-layer test, OCR limits, validation rules, confidence formula).
- Design system and screens: §8. Dark theme from the reference; one accent element per card,
  one glow per screen, blur only on top-level surfaces, solid fallback. Mobile-first:
  bottom tab bar < 768 px, rail 768–1023, sidebar ≥ 1024. Touch targets ≥ 44 px.
  No horizontal scroll at 360 px. Numbers in <span translate="no">, tabular-nums.
- i18n: every user-visible string through i18next keys; add the key to en, si and ta files
  (si/ta may be marked "TODO-review" until the native-speaker pass).

## Coding conventions
Python: type hints everywhere, mypy clean, Ruff format, docstrings on public functions,
no bare except, domain errors as typed exceptions mapped to error codes in one place.
TS: strict mode, no any, feature folders, components < 200 lines, hooks for data access,
formatters in lib/ (never format money inline). Names: snake_case (py), camelCase (ts),
PascalCase components. Comments explain WHY for non-obvious code; reference § numbers.
Tests sit next to the module's tests/ folder; test names describe behaviour.

## Working protocol for every task
1. Restate the requirement and point to the blueprint section.
2. Inspect existing code first; list files you will touch.
3. Propose the plan in a few bullets; for anything architectural, wait for approval.
4. Implement in small steps; keep the app runnable.
5. Run: backend `uv run ruff check . && uv run mypy app && uv run pytest`;
   frontend `pnpm lint && pnpm typecheck && pnpm test`.
6. Fix failures. Do not delete or skip failing tests to get green.
7. Explain what changed in beginner-friendly language (the user is learning), including any
   new commands or dependencies and why they are needed.
8. Update docs/checklist.md (done / remaining / known limitations) and add an ADR for any
   significant decision.
9. Name the next logical task.

## Milestones (§11) — do them in order, one at a time
M0 Foundation · M1 Tariff engine · M2 Design system + shell · M3 Auth + data + first deploy ·
M4 Bills + calculator · M5 Upload + PDF text · M6 OCR + review · M7 Analytics + demo data ·
M8 Assistant · M9 Knowledge (RAG) · M10 Languages + QA · M11 Release.
A milestone is done only when its completion criteria in §11 are met and the user agrees.

## Windows notes
PowerShell commands; paths with backslashes in docs; TESSERACT_CMD from .env in dev;
Docker only for building the deploy image (not needed for local development).

## Ask the user before
adding dependencies, creating workflows, changing the schema beyond §3, changing a tariff
YAML, marking anything verified, changing design tokens after sign-off, or deploying.

## Implementation notes (added during the build, 29 Nov 2026)
- pnpm is not installed on the dev machine; the frontend uses **npm** (`npm install`, `npm run dev`).
- Python 3.13 is installed locally; the code targets Python >= 3.12 and the Docker image uses 3.12.
- Local development runs without Supabase: `AUTH_MODE=local` (dev-only sign-in) + a local
  Postgres/pgvector in Docker (`docker compose up -d`). See README.md and docs/adr/0002.
- Tariff YAMLs in data/tariffs are DRAFT, machine-extracted from the PUCSL PDFs and awaiting the
  user's line-by-line verification. Do not mark them verified.
- The user authorised autonomous end-to-end implementation for the initial build; the
  "ask before" list below still applies to future work.
