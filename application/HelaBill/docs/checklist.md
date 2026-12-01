# HelaBill development checklist

Living checklist (blueprint §11). Last updated **29 Nov 2026**, at the end of the initial
autonomous build. ✅ done and tested · 🟡 partial or unverified · ⬜ not started.

## Milestones

| Milestone | Status | Notes |
| --- | --- | --- |
| M0 Foundation | ✅ | uv + npm projects, Ruff/mypy/ESLint/Prettier, `.gitignore`, `.env.example` files, README, ADRs. CI workflow **not created**: it must go in the repo-root `.github/` and needs your approval. |
| M1 Tariff engine | 🟡 | Engine done: 100 % coverage, 51 fixture golden cases, boundary, property and failure tests, CLI. **Tariff YAMLs are machine-extracted drafts awaiting your line-by-line verification. Real-rate golden cases are pending.** |
| M2 Design system + shell | 🟡 | Tokens, primitives, phone/tablet/desktop shells, all screens. Checked by hand at 375 px and desktop. `--text-3` was raised to `#8A939A` for WCAG AA (**needs your sign-off**). No reference image was in the repo. |
| M3 Auth + data + first deploy | 🟡 | Schema (0001 exact + 0002), RLS, triggers, JWT verification, isolation tests (user B → 404 on all 14 probes), local auth. **Supabase, SMTP and deployment not done** (no accounts). Docker image builds and runs. |
| M4 Bills + calculator | ✅ | Manual entry, calculator, history with pagination, detail, compare, delete, breakdown. Overlap → 409. Immutable calculations. |
| M5 Upload + PDF text | ✅ | Upload gate (magic bytes, 10 MB, 5 pages, EXIF strip, duplicates), Storage interface, jobs runner (retry/back-off, restart-safe), text-layer detector, review and confirm. |
| M6 OCR + review | 🟡 | Preprocessing, Tesseract adapter, layouts, confidence, synthetic generator, benchmark: 0 % silent errors on all kinds. Degraded-photo accuracy is low. **No real-bill layout validation.** Image crops at the bbox in review are not drawn yet. |
| M7 Analytics + demo data | 🟡 | Summary, consumption, flags, charts with table alternatives, demo seeder. **RECON-SL not imported** (needs your IEEE download). |
| M8 Assistant | 🟡 | Tools, prompt, SSE, numeric and citation guards, quotas, AI-down paths, all tested with a fake LLM. **Not live-tested with Gemini.** |
| M9 Knowledge (RAG) | 🟡 | Ingestion, chunker, embeddings (Gemini), hybrid retrieval + RRF, citations, knowledge UI, admin ingest. Keyword-only without a key. Starter eval (20 English Qs): hit@6 0.875, refusal 1.0. **The full 120-question trilingual set is not built.** |
| M10 Languages + QA | 🟡 | en/si/ta files with key-parity test, translate guard, security checklist mostly done. **Native-speaker review, Playwright, axe and Lighthouse not done.** |
| M11 Release | ⬜ | Keep-alive and backup workflows, production config, deployment. |

## Security checklist (§9)

- ✅ Upload: magic-byte type check, 10 MB limit, ≤ 5 pages, image re-encode (strips EXIF/GPS), random storage names, private storage, SHA-256 duplicate check, decompression-bomb guard
- 🟡 PDF opened with page/memory limits. No hard per-PDF time limit yet (OCR has a 60 s per-page timeout)
- ✅ Secrets: `.env` git-ignored, `.env.example` blank, bundle scanned for secret-shaped strings (backend test)
- ✅ Headers: `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`, HSTS in production, strict CORS allow-list
- 🟡 CSP: not set by the API (it serves JSON). Set it on the static host at deployment
- ✅ Logging: JSON with request ID; e-mails and bearer tokens masked; no file contents, fields or chat text logged
- ✅ Retention: `purge_expired` job deletes originals after 90 days; delete-account removes rows, files and the auth user (local mode tested; Supabase admin call unverified)
- ✅ Account numbers stored only as HMAC + last 4
- ✅ Rate limits per user/IP (upload, calculator, search, dev-auth); AI per-user and global daily caps; admin role from `app_metadata.role`
- ✅ Prompt injection: curated sources only, retrieved text framed as reference data, read-only tools, guards
- ✅ Global error handler returns the standard error body; no stack traces in responses
- ⬜ GitHub secret scanning / push protection (repo setting, yours to enable)

## Decisions needing your input

1. **Verify the three tariff YAMLs** against the PUCSL PDFs, then mark them verified via the admin API.
   Also confirm the 1 April 2026 start date.
2. Billing policies (period scaling, fixed charge rule, proration, rounding, cross-version split)
   and the **SSCL rate and its base** need evidence (§6).
3. A real (redacted) CEB bill image, to confirm layout anchors and Sinhala labels.
4. Design sign-off, including the `--text-3` contrast change.
5. Approval to create root-level GitHub workflows (CI, keep-alive, backup).
6. Accounts: Supabase project, Gemini key, SMTP sender, RECON-SL download.

## Known limitations

- Draft tariffs; levies excluded; all results are labelled estimates.
- Extraction accuracy on real bills is unknown (synthetic bills only).
- The review screen lists bbox data but does not yet show an image crop per field. PDFs show "No image preview".
- The keyword-retrieval no-answer threshold is not tuned (RRF scores are flat without vectors).
- Assistant answers are generated in full before streaming, so guards run first (ADR 0007). The first token waits for the whole answer.
- No desktop assistant drawer (the assistant is a full page); no admin UI (admin is API-only).
- Sinhala/Tamil UI strings are machine-drafted (`_meta.status: TODO-review`).
