# HelaBill

AI-assisted analysis of Sri Lankan domestic electricity bills. Upload a bill (PDF/JPG/PNG),
check the extracted fields, then get a deterministic recalculation from the published tariff,
consumption analytics and an assistant that explains with cited sources.

> **Status: MVP, local development.** Everything below runs on one Windows machine. The
> Supabase, Gemini and hosting integrations are implemented but need your accounts and keys
> (see [External services](#external-services)). The tariff data is **DRAFT and unverified**
> (see [Tariff data](#tariff-data-read-this)).

Full specification: [docs/BLUEPRINT.md](docs/BLUEPRINT.md) · API contract:
[docs/api-contract.md](docs/api-contract.md) · decisions: [docs/adr/](docs/adr/) · progress:
[docs/checklist.md](docs/checklist.md)

## Architecture in one minute

```
React 19 + Vite (frontend/)  ──HTTPS JSON──▶  FastAPI modular monolith (backend/)
   │ signs in with Supabase Auth                 ├─ api/v1      routers (no business logic)
   │ (or local dev auth)                         ├─ services    use cases (bills, extraction, tariffs)
   ▼                                             ├─ documents   upload gate, PDF text-layer test
Supabase Auth                                    ├─ ocr         OpenCV preprocessing + Tesseract
                                                 ├─ extraction  layouts (YAML), validation, confidence
packages/tariff_engine  ◀── the ONLY code that   ├─ analytics   history, change, flags
(pure Python, Decimal)      produces money       ├─ assistant   Gemini client, tools, guards, SSE
                                                 ├─ rag         chunker, embeddings, hybrid retrieval
                                                 └─ jobs        Postgres-backed background queue
                                                        │
                                   Postgres + pgvector (Supabase, or Docker locally)
                                   File storage (Supabase Storage, or backend/var locally)
```

- Money is computed only by `packages/tariff_engine` (Python `Decimal`), and money crosses the API as strings.
- The AI never calculates amounts. A numeric guard removes any figure that didn't come from a tool.
- Nothing extracted from a bill is used until you confirm it. Uncertain fields are flagged.

## Prerequisites (Windows)

| Tool | Version used | Needed for |
| --- | --- | --- |
| Python | 3.12 or 3.13 | backend |
| [uv](https://docs.astral.sh/uv/) | 0.13 | Python packages and virtualenv |
| Node.js | 24 LTS (npm 11) | frontend |
| Docker Desktop | 29 | local Postgres + pgvector (and the deploy image) |
| Tesseract 5 *(optional)* | 5.x with Sinhala and Tamil data | OCR of photos and scanned PDFs |

Without Tesseract, digital PDFs still work through their text layer. Photos are marked
"OCR unavailable" and you can enter the bill manually. To install Tesseract, use the
UB-Mannheim Windows installer, tick **Sinhala** and **Tamil** under additional language data, then
set `TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe` in `backend\.env`.

## First-time setup

All commands are PowerShell, run from `C:\Development\HelaBill\application\HelaBill`.

1. Start the local database:

```powershell
docker compose up -d
```

2. Install the backend and create its config:

```powershell
cd backend; uv sync; Copy-Item .env.example .env
```

Open `backend\.env` and set `LOCAL_JWT_SECRET` and `ACCOUNT_REF_PEPPER` to long random strings.
You can generate one with:

```powershell
uv run python -c "import secrets; print(secrets.token_urlsafe(48))"
```

3. Create the database tables:

```powershell
uv run alembic upgrade head
```

4. Optional: load the HelaBill explainers into the knowledge base, and create a demo account
   with 8 months of **synthetic** bills:

```powershell
uv run python -m app.rag.cli --explainers
```

```powershell
uv run python ..\tools\seed_demo.py
```

The demo account's dev-only test credentials are in `tools/seed_demo.py`.

5. Install the frontend:

```powershell
cd ..\frontend; npm install; Copy-Item .env.example .env.local
```

Leave the Supabase values empty to use local development sign-in.

## Running

Use two terminals.

**Backend** (http://localhost:8000, interactive API docs at http://localhost:8000/docs):

```powershell
cd C:\Development\HelaBill\application\HelaBill\backend; uv run uvicorn app.main:app --reload --port 8000
```

**Frontend** (http://localhost:5173):

```powershell
cd C:\Development\HelaBill\application\HelaBill\frontend; npm run dev
```

Open http://localhost:5173. Use **Create account**, or log in with the demo account. The
"Development mode — local auth" badge means you are on local sign-in, not Supabase.

## Tests and checks

| What | Command (from the folder shown) | Result at hand-over |
| --- | --- | --- |
| Tariff engine: tests + 100 % coverage | `packages\tariff_engine> uv run pytest --cov` | 155 passed, 100 % line + branch |
| Backend tests (needs `docker compose up -d`) | `backend> uv run pytest` | 102 passed, 0 skipped once the frontend is built |
| Backend lint / types | `backend> uv run ruff check . ; uv run mypy app` | clean |
| Frontend tests | `frontend> npm test` | 86 passed |
| Frontend lint / types / build | `frontend> npm run lint ; npm run typecheck ; npm run build` | clean |
| Extraction benchmark | `backend> uv run python ..\tools\synth_bills\generate.py --count 60 ; uv run python ..\eval\ocr\benchmark.py` | see below |
| Retrieval eval (starter set) | `backend> uv run python ..\eval\assistant\score_retrieval.py` | see below |

Backend tests use a separate `helabill_test` database. They create it, migrate it with Alembic
and empty it between tests, so your development data is not touched.

**Extraction benchmark (60 synthetic bills, 29 Nov 2026).** The photo kinds were run inside the
Docker image, which has Tesseract 5.5 eng/sin/tam.

| Kind | Field accuracy | Silent error rate, key fields (target ≤ 1 %) | Flagged for review |
| --- | --- | --- | --- |
| Digital PDF (text layer) | 100 % | 0 % | 0 % |
| Clean phone photo (OCR) | ≈ 99.6 % | 0 % | 47.5 % |
| Degraded photo: blur, skew, glare (OCR) | 20–45 % | 0 % | 81.7 % |

Synthetic bills follow HelaBill's own layout config. Accuracy on **real** CEB bills is unknown
until real samples are added (see Known limitations).

## Tariff data (read this)

`data/tariffs/` holds three versions: 2025-10-15, 2026-04-01 and 2026-05-11. Their rates were
**machine-extracted** from the official PUCSL Annex 2 PDFs on 29 Nov 2026, and the source URL and
file hash are recorded in each file. They are all `status: draft`. Before they count as
official, someone must check every line against the PDF and then mark each version verified
with `POST /api/v1/admin/tariffs/{id}/verify`. Until then:

- `TARIFF_ALLOW_DRAFT=true` (development only) lets the app use them. Every result is labelled
  **Estimate** with the notice "Unverified tariff data — not official".
- SSCL and other levies are **not included**. The tables don't state them, so every result
  carries `LEVIES_UNVERIFIED`.
- Billing rules for non-30-day periods, the fixed charge, rounding and period splits are named
  policies marked UNVERIFIED (blueprint §6, ADR 0006).

## Environment variables

`backend/.env.example` and `frontend/.env.example` describe every variable. The key ones:

| Variable | Where | Purpose |
| --- | --- | --- |
| `AUTH_MODE` | backend | `local` (dev sign-in) or `supabase` |
| `LOCAL_JWT_SECRET` | backend | signs dev tokens (local mode only, 32+ chars) |
| `DATABASE_URL` | backend | `postgresql+asyncpg://…` (local Docker, or Supabase **session pooler**) |
| `STORAGE_BACKEND` | backend | `local` or `supabase` |
| `SUPABASE_URL`, `SUPABASE_JWKS_URL`, `SUPABASE_SECRET_KEY` | backend | Supabase mode |
| `GEMINI_API_KEY`, `GEMINI_CHAT_MODEL` | backend | enable the assistant and vector search |
| `ACCOUNT_REF_PEPPER` | backend | HMAC key for account numbers (never stored in full) |
| `TARIFF_ALLOW_DRAFT` | backend | dev only: use draft tariffs, labelled as estimates |
| `TESSERACT_CMD` | backend | path to `tesseract.exe` if it isn't on PATH |
| `VITE_API_BASE_URL` | frontend | backend URL |
| `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY` | frontend | Supabase sign-in (publishable key only) |

Real `.env` files are git-ignored. Never put secrets in `.env.example` or in frontend variables.

## External services

| Service | Status in this build | To enable |
| --- | --- | --- |
| **Gemini** (assistant + embeddings) | Implemented, tested with a scripted fake. **Not live-tested** (no key). Without a key the assistant shows "unavailable" and search runs keyword-only. | Create a key in Google AI Studio. Set `GEMINI_API_KEY` and `GEMINI_CHAT_MODEL` (copy the current Flash model ID) in `backend\.env`, restart, then re-run the explainer ingestion to add vectors. |
| **Supabase Auth** | Implemented (JWKS verification in the backend, supabase-js in the frontend). **Not live-tested.** | Create a project (Singapore), switch to the new publishable/secret keys, set `AUTH_MODE=supabase` plus the `SUPABASE_*` variables in `backend\.env`, and the two `VITE_SUPABASE_*` values in `frontend\.env.local`. Configure custom SMTP (blueprint P6) for real sign-up emails. |
| **Supabase Postgres** | Same SQL as local; migrations run on any Postgres 15+ with `vector` and `btree_gist`. | Enable the `vector` extension. Set `DATABASE_URL` to the **session pooler** string (scheme `postgresql+asyncpg://`), then run `uv run alembic upgrade head`. |
| **Supabase Storage** | Implemented over the REST API. **Not live-tested.** | Create a **private** bucket `bills`. Set `STORAGE_BACKEND=supabase`. |
| **Render / static hosting** | `backend/Dockerfile` builds and runs (verified locally). Not deployed. | `docker build -f backend/Dockerfile -t helabill-api .` from this folder, then deploy. Workflows (CI, keep-alive, backups) must go in the repo-root `.github/workflows/` and need your approval first. |

## Repository layout

```
backend/            FastAPI app, Alembic migrations, tests (pytest), Dockerfile
frontend/           React app (Vite, TypeScript, Tailwind v4), tests (Vitest)
packages/tariff_engine/  pure tariff engine + tests (100 % coverage) + CLI
data/tariffs/       tariff versions (DRAFT)    data/kb/  HelaBill explainers   data/kb_manifest.yaml
tools/synth_bills/  synthetic bill generator   tools/seed_demo.py  demo account
eval/               golden tariff cases, OCR benchmark, retrieval eval, results/
docs/               BLUEPRINT.md, api-contract.md, checklist.md, adr/
docker-compose.yml  local Postgres + pgvector
```

## Known limitations

See [docs/checklist.md](docs/checklist.md) for the full list. The most important:

- **Tariffs are unverified drafts, and levies are excluded.** No result is official.
- **No real CEB bills were available.** The extraction layout (`ceb_ebill_v1`) uses typical English
  labels and has not been confirmed against real bills. Sinhala/Tamil anchors are placeholders.
- **Degraded photos** are mostly sent to manual review (low accuracy, but no silent errors in the benchmark).
- **Gemini, Supabase and deployment have not been tested live** (no credentials).
- The Sinhala and Tamil UI text is machine-drafted and needs a native-speaker review.
- No Playwright end-to-end or axe accessibility suite yet. Key journeys were checked by hand in a
  browser at 375 px and desktop widths.

## Disclaimer

HelaBill is independent. It is not affiliated with CEB, LECO or PUCSL and cannot see your
electricity account. Synthetic sample bills carry a "SYNTHETIC SAMPLE" watermark and no utility
branding.
