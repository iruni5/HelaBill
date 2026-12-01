# ADR 0003: Extensions to the §3 schema

**Status:** accepted · **Date:** 2026-11-29

Migration 0001 implements §3 exactly. Migration 0002 adds:

| Change | Why |
| --- | --- |
| `documents.stage`, `documents.progress_pct` | §4 `GET /documents/{id}` must return `stage` and `progress_pct`. |
| `kb_chunks.embedding` nullable | Knowledge can be ingested and searched by full-text without a Gemini key. Vectors are back-filled later. |
| `bills.meter_digits` | Records the digit count that justified a meter roll-over (§5 rule). |

Two data conventions were also adopted:
- `extracted_fields.raw_text` for `account_number` holds `hmac-sha256:<hex>`, never the number. The
  API never returns it.
- `extraction_runs.page_metrics` ends with a `{"kind": "field_base_conf"}` entry holding each
  field's pre-check confidence, so checks can be re-run after user corrections.
