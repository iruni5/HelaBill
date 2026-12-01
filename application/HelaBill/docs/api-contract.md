# HelaBill API contract (v1)

The implemented contract between `frontend/` and `backend/`. It follows blueprint §4, with the
extensions marked **(ext)**. All routes are under `/api/v1`. FastAPI also serves the live OpenAPI
spec at `/openapi.json` and interactive docs at `/docs`.

## Conventions

- **Auth:** `Authorization: Bearer <access token>` unless marked *public*. A missing or invalid token returns
  `401 UNAUTHENTICATED`. Another user's resource returns `404` (never `403`).
- **Money, units, rates and confidences** are **decimal strings** (`"4512.37"`, `"145.00"`, `"0.950"`).
  Dates are `YYYY-MM-DD`. Timestamps are ISO-8601 UTC.
- **Billing periods are half-open:** `period_end` is the first day *not* covered, the same convention as
  Postgres `daterange '[)'`. Days = `period_end − period_start`. A bill read on 12 Oct and next read
  on 11 Nov has `period_start=2026-10-12` and `period_end=2026-11-11` (30 days).
- **Error body (every error):**
  `{"error": {"code": "BILL_PERIOD_OVERLAP", "message": "safe text", "details": {}, "request_id": "…"}}`
- **Pagination:** `?limit=20&cursor=<opaque>` → `{"items": [...], "next_cursor": "…" | null}`
- **Rate limits** return `429` with a `Retry-After` header: uploads 10/hour, assistant 20/day, calculator 60/minute.

## Auth modes

| `AUTH_MODE` | Who signs users in | Token |
| --- | --- | --- |
| `supabase` | The frontend calls Supabase Auth (`supabase-js`): sign-up, login, reset, verify | Supabase JWT verified against JWKS |
| `local` **(ext, development only)** | `POST /dev-auth/register` and `/dev-auth/login` below | HS256 JWT signed with `LOCAL_JWT_SECRET` |

`local` mode exists so the app runs end-to-end without a Supabase project. The backend refuses to
start with `AUTH_MODE=local` unless `APP_ENV=development`. The UI shows a "Development mode" badge.

- `POST /dev-auth/register` *(public, local mode only)* `{email, password (≥10 chars), display_name?, preferred_language?}`
  → `201 {access_token, token_type: "bearer", expires_in, user: {id, email}}` · `409 EMAIL_TAKEN` · `422`
- `POST /dev-auth/login` *(public, local mode only)* `{email, password}` → `200` same shape · `401 INVALID_CREDENTIALS`
- In `supabase` mode both routes return `404`.

## Health (public)

- `GET /health` → `{status: "ok", version, environment, auth_mode, ai_available, ocr_available,
  tariffs: {verified, draft, allow_draft}}`
- `GET /health/deep` → `{db: "ok"}` or `503 DB_UNAVAILABLE`

## Profile and premises

`Premises = {id, nickname, utility: "CEB"|"LECO", tariff_category, account_ref_last4|null, created_at}`

- `GET /me` → `{id, email, display_name, preferred_language: "en"|"si"|"ta", is_admin, premises: Premises[]}`
- `PATCH /me` `{display_name?, preferred_language?}` → same as `GET /me`
- `DELETE /me` `{confirm: "DELETE"}` → `202 {status: "deleted"}` (removes rows, stored files and the auth user)
- `GET /premises` **(ext)** → `{items: Premises[]}`
- `POST /premises` `{nickname, utility?, account_ref?}` → `201 Premises` · `409 PREMISES_EXISTS`

If a user has no premises, routes that need one (`POST /bills`, `/documents/{id}/confirm`) create a
default one called "Home".

## Documents (upload → extraction → review → confirm)

Statuses are `uploaded | queued | processing | needs_review | confirmed | failed`. Stages are
`queued | reading | extracting | checking | done | failed`.

- `POST /documents` multipart (`file`, `premises_id?`) → `202 {document_id, job_id, status}`
  · `409 DUPLICATE_UPLOAD {details.existing_document_id}` · `413 FILE_TOO_LARGE` · `415 UNSUPPORTED_TYPE`
  · `422 TOO_MANY_PAGES` · `429`
- `GET /documents` → `{items: [{id, filename, status, created_at, bill_id|null}], next_cursor}`
- `GET /documents/{id}` → `{id, filename, mime_type, status, stage, progress_pct, error_code|null, created_at, bill_id|null}`
- `GET /documents/{id}/file-url` → `{url, expires_at}`. The `url` may be relative (`/api/v1/files/…`); prefix it with the API origin.
- `GET /documents/{id}/extraction` → `Extraction` · `409 NOT_READY`
- `PATCH /documents/{id}/extraction` `{fields: {name: "value" | null}}` → `Extraction`. A string accepts or corrects the
  field (status `corrected`). `null` clears it (status `missing`).
- `POST /documents/{id}/confirm` `{premises_id?}` → `201 {bill_id, calculation: Calculation}`
  · `409 BILL_PERIOD_OVERLAP {details.existing_bill_id}` · `422 UNRESOLVED_FIELDS {details.fields}`
- `DELETE /documents/{id}?with_bill=true|false` → `204`

```
Extraction = {
  document_id, run_id, route: "text"|"ocr"|"hybrid", layout_id,
  fields: [{name, value|null, raw_text|null, confidence|null, status: "ok"|"needs_review"|"missing"|"corrected",
            page|null, bbox: {x0, y0, x1, y1, page_width, page_height}|null, user_value|null}],
  checks: [{rule, passed, message, fields: [name]}],
  can_confirm: boolean, unresolved: [name]
}
```

Field names: `account_number, period_start, period_end, billing_days, prev_reading, curr_reading,
units_kwh, tariff_category, energy_charge, fixed_charge, sscl, arrears, total_payable, due_date`.
`account_number` is masked in responses (only the last 4 digits are shown) and is never stored in full.

## Calculations

```
Calculation = {
  id|null, created_at|null, engine_version, total, energy_total, fixed_total, levy_total,
  is_estimate, warnings: [code],
  line_items: [{label_key, kind: "energy"|"fixed"|"levy", units|null, rate|null, amount,
                block_from|null, block_to|null, tariff_version_id, segment, source_pages}],
  segments: [{index, tariff_version_id, start, end, days, units_kwh, regime_id}],
  tariff_versions: [{id, status: "draft"|"verified"|"retired", effective_from, effective_to|null,
                     source: {title, url, pages}}]
}
```

Warning codes: `TARIFF_UNVERIFIED`, `SPLIT_RULE_UNVERIFIED`, `LEVIES_UNVERIFIED`,
`POLICY_UNVERIFIED.<policy>`. `label_key` values: `block.<from>_<to|plus>`, `fixed_charge`, `levy.<ID>`.

- `POST /calculator` *(public, stores nothing)* `{category?: "DOMESTIC", period_start, period_end, units_kwh? | prev_reading + curr_reading, meter_digits?}`
  → `Calculation` · `422 NO_TARIFF_FOR_DATE` · `422 INVALID_INPUT`

## Bills

```
Bill = {id, premises_id, document_id|null, source: "upload"|"manual"|"synthetic", period_start, period_end, days,
        prev_reading|null, curr_reading|null, meter_rollover, units_kwh, tariff_category, printed_total|null,
        printed_breakdown: {}, due_date|null, confirmed_at}
BillSummary = {id, period_start, period_end, days, units_kwh, printed_total|null, calculated_total|null,
               difference|null, daily_avg_kwh, cost_per_kwh|null, is_estimate, source, regime_ids: [str],
               tariff_version_ids: [str]}
```

`difference = printed_total − calculated_total` (null when either is missing).

- `POST /bills` `{premises_id?, period_start, period_end, units_kwh? | prev_reading + curr_reading, meter_digits?, printed_total?, due_date?, tariff_category?}`
  → `201 {bill, calculation}` · `409 BILL_PERIOD_OVERLAP` · `422`
- `GET /bills?premises_id&from&to&limit&cursor` → `{items: BillSummary[], next_cursor}` (newest first)
- `GET /bills/{id}` → `{bill, calculation, summary: BillSummary, document: {id, filename}|null}`
- `PATCH /bills/{id}` (any `POST /bills` field) → `{bill, calculation}`, a new immutable calculation row
- `DELETE /bills/{id}` → `204`
- `GET /bills/compare?a=&b=` → `{a: BillSummary, b: BillSummary, deltas: {units, units_pct, total, total_pct, daily_avg, cost_per_unit, days}, explanation_keys: [key], different_premises}`.
  Deltas are `b − a` as strings (any may be null). Keys: `units_up`, `units_down`, `units_same`,
  `crossed_60_regime`, `crossed_180_regime`, `longer_period`, `shorter_period`, `different_tariff_version`, `estimate_involved`.

## Tariffs (public)

- `GET /tariffs?category` → `{items: [{id, category, effective_from, effective_to, status, source: {title, url, pages}}], allow_draft}`
- `GET /tariffs/{id}` → item + `{base_period_days, regimes: [{id, min_kwh_exclusive, max_kwh, blocks: [{from, to, energy_rate, fixed_charge}]}],
  levies: [{id, rate, base}], policies: {name: value}, policies_verified: [name], advisories: [code], notes}`

## Analytics

- `GET /analytics/summary?premises_id` → `{latest_bill: BillSummary|null, previous_bill: BillSummary|null,
  change_vs_previous: {units, units_pct, total, total_pct, daily_avg, daily_avg_pct}|null, avg_daily_kwh|null, avg_cost_per_kwh|null,
  bill_count, has_demo_data, flags: [{code, severity: "info"|"warn", params: {}}]}`.
  Flag codes: `UNUSUAL_INCREASE`, `UNUSUAL_DECREASE`, `CROSSED_60_REGIME`, `CROSSED_180_REGIME`,
  `PRINTED_TOTAL_DIFFERS`, `ESTIMATE`.
- `GET /analytics/consumption?premises_id&from&to` → `{points: [{bill_id, period_start, period_end, days, units_kwh, daily_avg, total|null, is_estimate, source}]}` (oldest first)

## Assistant

`Citation = {id: "c1", chunk_id, document_id, title, publisher, published_on|null, url, page|null, section|null, snippet}`

- `POST /assistant/conversations` `{language}` → `201 {id, title, language, created_at, updated_at}`
- `GET /assistant/conversations` → `{items: [...], next_cursor}`
- `GET /assistant/conversations/{id}` → `{id, title, language, created_at, updated_at, messages: [{id, role: "user"|"assistant", content, citations: Citation[], created_at}]}`
- `DELETE /assistant/conversations/{id}` → `204`
- `GET /assistant/usage` **(ext)** → `{requests_today, daily_limit, available}`
- `POST /assistant/conversations/{id}/messages` `{content, context?: {bill_id}}` → `text/event-stream`, or, before the stream
  starts, `429 AI_DAILY_LIMIT` / `503 AI_UNAVAILABLE`. Events:
  - `tool` `{name}`: the assistant called a tool (show "Checking your bill…")
  - `citation` `Citation`
  - `token` `{text}`: append to the answer
  - `done` `{message_id, content, citations, usage: {requests_today, daily_limit}, guard: {numeric_removed, citations_removed}}`
  - `error` `{code, message}`

  Each event is `event: <name>\ndata: <json>\n\n`.

## Knowledge (public)

- `GET /knowledge/documents?language&q` → `{items: [{id, title, publisher, doc_type, published_on|null, url, language, status}]}`
- `GET /knowledge/search?q&language` → `{results: [{document: {id, title, publisher, url, published_on}, section, page, snippet, score}]}`

## Admin (requires `app_metadata.role = "admin"` in the token)

- `POST /admin/knowledge/documents` multipart (`file`, `source_url`, `title`, `publisher`, `doc_type`, `language`, `published_on?`) → `202 {job_id, document_id}` · `409`
- `POST /admin/tariffs/import` multipart (`file`: YAML) → `201 {versions: [id]}` · `422 RULES_INVALID`
- `POST /admin/tariffs/{id}/verify` `{verified_by}` → version · `409 OVERLAP`
