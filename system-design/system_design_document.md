# HelaBill — System Design Document

## 1. Purpose and Scope
**HelaBill** is an independent consumer utility assistant designed to help Sri Lankan domestic electricity consumers inspect, verify, and understand their monthly electricity bills in **English**, **Sinhala**, and **Tamil**.

This document defines the architecture, data boundaries, calculation guarantees, and safety guardrails of the HelaBill system. It explicitly distinguishes **verified production rules** from **prototype/draft assumptions**.

---

## 2. Core Architectural Principles
1. **Separation of Calculation and Generation:** Large Language Models (LLMs) are probabilistic text generators and must never perform financial arithmetic or invent tariff rates. All monetary figures come exclusively from a deterministic tariff engine using fixed-precision `Decimal` arithmetic.
2. **Retrieval-Grounded Explanations:** Regulatory and billing-rule explanations are grounded in curated source documents (e.g., PUCSL tariff decisions and plain-language explainers) retrieved at query time with explicit source citations (`c1`, `c2`, ...).
3. **Explicit Uncertainty and Draft Labelling:** Where tariff tables, levies (such as SSCL), or billing edge-case rules have not yet been manually verified, the UI and assistant surface explicit warning flags (`TARIFF_UNVERIFIED`, `LEVIES_UNVERIFIED`, `POLICY_UNVERIFIED.*`) and label outputs as **Estimates**.
4. **Privacy by Minimisation:** Personally identifiable information (PII) such as customer names, street addresses, and raw account numbers is never transmitted to the external LLM provider.

---

## 3. High-Level Architecture
HelaBill follows a four-tier modular architecture:

| Layer | Technology | Responsibility |
| :--- | :--- | :--- |
| **Presentation Layer** | React, TypeScript, Vite | Multilingual UI (`EN`, `සිංහල`, `தமிழ்`), bill upload/manual entry, deterministic calculator, Knowledge Centre, and Assistant chat interface. |
| **Application & Orchestration Layer** | Python, FastAPI | Authentication, bill lifecycle management, read-only tool orchestration, prompt assembly, and post-generation output guards. |
| **Deterministic Engine & Guard Layer** | Python (`Decimal`), Regex/AST Verifiers | Versioned block-tariff calculation, pro-rata/period handling, numeric consistency checks, and citation verification. |
| **Data & Retrieval Layer** | PostgreSQL + `pgvector`, Google Gemini API | Relational storage for hashed account metadata, versioned tariffs, and bills; hybrid vector + keyword retrieval over chunked knowledge documents. |

---

## 4. End-to-End Request Workflows

### 4.1 Bill Calculation & Verification Flow
1. **Input Acquisition:** The user either uploads a bill image/PDF (`JPG`, `PNG`, `PDF` up to 10 MB / 5 pages) or enters reading dates and consumed units (`kWh`) manually.
2. **User Confirmation Gate:** Any extracted fields (billing period start/end, `kWh` units, printed total) must be confirmed by the user before calculation runs.
3. **Deterministic Tariff Evaluation:**
   - The engine selects the tariff schedule effective for the billing period (e.g., `LK-DOMESTIC-2026-05-11`).
   - Consumption is partitioned across domestic consumption blocks (e.g., `0–60 kWh`, `61–90 kWh`, `91–120 kWh`) and combined with the applicable fixed charge.
   - An itemised breakdown and comparison against the user's printed bill total are returned alongside verification flags.

### 4.2 Grounded Assistant (RAG + Tool Use) Flow
1. **Context Minimisation:** When a user asks a question in the Assistant view, the backend constructs a sanitised context payload containing only:
   - User question and preferred UI language.
   - Non-identifying bill summary (billing period dates, days, `kWh`, tariff version ID, and deterministic line items)—**no names, addresses, or account numbers**.
2. **Hybrid Retrieval:** The retriever queries `pgvector` embeddings and keyword indexes over ingested PUCSL schedules and plain-language explainers, returning top-$k$ passages tagged `c1` through `c_k`.
3. **Controlled Generation:** Google Gemini generates an explanation constrained by a system prompt requiring:
   - Plain-language clarity matched to the user's language.
   - Inline citation tags (`c1`, `c2`) for every regulatory or policy statement.
   - Explicit refusal when official sources do not confirm a rule.
4. **Post-Generation Output Guards:**
   - **Numeric Guard:** Extracts monetary/unit numbers from the draft response and verifies exact agreement with tool outputs from the tariff engine or user-confirmed bill fields.
   - **Citation Guard:** Ensures regulatory assertions carry valid chunk references and attaches structured source badges (`c1`, `c2`) plus estimate disclaimers where draft rules apply.

---

## 5. Privacy, Security, and Regulatory Alignment
Designed with reference to Sri Lanka's **Personal Data Protection Act, No. 9 of 2022** (and 2025 Amendment):
- **Account Pseudonymisation:** Utility account numbers are stored as a keyed cryptographic hash (`ACCOUNT_REF_PEPPER`) plus the last four digits for display; customer names are not persisted by default.
- **Retention Limits:** Uploaded bill files are stored privately and scheduled for automatic deletion after 90 days, with immediate full deletion available on account removal.
- **Third-Party API Hygiene:** Only minimal, non-PII billing figures and user questions are sent to Gemini, and users are informed of API data-handling terms in the **About** view.