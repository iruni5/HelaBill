# HelaBill — API & Data Schema Overview

## 1. Core Relational & Vector Entities (PostgreSQL + `pgvector`)

| Table / Entity | Key Fields | Purpose |
| :--- | :--- | :--- |
| `users` | `id`, `email`, `auth_provider`, `preferred_lang`, `created_at` | Stores user account preferences without utility customer PII. |
| `bills` | `id`, `user_id`, `account_ref_hash`, `account_last4`, `period_start`, `period_end`, `days`, `units_kwh`, `printed_total`, `status` | Stores user-confirmed bill parameters and pseudonymised account references. |
| `bill_uploads` | `id`, `bill_id`, `storage_key`, `mime_type`, `expires_at` | Tracks uploaded bill files for automatic 90-day deletion. |
| `tariff_versions` | `version_code`, `category`, `effective_from`, `effective_to`, `verification_status`, `source_url` | Versioned PUCSL tariff schedules (e.g., `LK-DOMESTIC-2026-05-11`, `draft` vs. `verified`). |
| `tariff_blocks` | `id`, `tariff_version_id`, `min_kwh`, `max_kwh`, `unit_rate_lkr`, `fixed_charge_lkr` | Exact block rates and fixed charges used by the deterministic calculator. |
| `knowledge_documents` | `id`, `doc_key`, `title`, `language`, `doc_type`, `source_url`, `status` | Metadata for official PUCSL notices and plain-language explainers. |
| `knowledge_chunks` | `id`, `document_id`, `chunk_index`, `content`, `embedding (vector)`, `tsv (tsvector)` | Structure-aware chunks indexed for hybrid dense (`pgvector`) and lexical search. |
| `chat_sessions` / `chat_messages` | `id`, `user_id`, `bill_id`, `role`, `content`, `citations_json`, `warnings_json` | Persists assistant conversation history and structured source citations. |

---

## 2. Key Backend API Endpoints (FastAPI)

| Method & Path | Description | Guardrails / Notes |
| :--- | :--- | :--- |
| `POST /api/auth/local` | Local development authentication (disabled in production). | Issues signed JWT (`LOCAL_JWT_SECRET`). |
| `POST /api/bills/upload` | Uploads a bill PDF/image (`<= 10 MB`) for extraction. | Enforces file type/size limits; schedules 90-day expiry. |
| `POST /api/bills` | Creates or confirms a bill record from manual or reviewed inputs. | Triggers deterministic calculation against active tariff version. |
| `POST /api/calculator/estimate` | Stateless quick calculation for given dates and `kWh` units. | Persists nothing; returns itemised lines and `Estimate` status. |
| `GET /api/knowledge` | Searches official documents and explainers by keyword and language. | Supports `All`, `EN`, `SI`, and `TA` filters. |
| `POST /api/assistant/chat` | Runs the RAG + tool-grounded assistant for a user question. | Strips PII; runs Numeric Guard and Citation Guard before returning response. |