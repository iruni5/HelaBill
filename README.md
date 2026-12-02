# HelaBill

**A Retrieval-Augmented LLM System for Interpreting Electricity Bills and Regulatory Notices for Sri Lankan Consumers**

HelaBill is an independent consumer utility assistant designed to help Sri Lankan domestic electricity consumers inspect, verify, and understand their monthly electricity bills in **English**, **Sinhala (`සිංහල`)**, and **Tamil (`தமிழ்`)**.

> **Disclaimer:** HelaBill is an independent academic prototype developed for **PUSL3205 (Applied Generative AI)** and is **not** affiliated with the Ceylon Electricity Board (CEB), Lanka Electricity Company (LECO), or the Public Utilities Commission of Sri Lanka (PUCSL). Monetary calculations using draft tariff tables are labelled as **Estimates** and do not constitute official utility bills.

---

## Key Features & Design Principles

- **Deterministic Tariff Engine:** Separates financial arithmetic from LLM generation. All block-rate energy charges (`0–60 kWh`, `61–90 kWh`, `91–120 kWh`, etc.) and fixed charges are computed using fixed-precision `Decimal` logic against versioned tariff schedules (e.g., `LK-DOMESTIC-2026-05-11`).
- **Retrieval-Grounded Assistant:** Uses hybrid dense vector (`pgvector`) and keyword retrieval over curated PUCSL tariff notices and plain-language explainers to provide inline-cited (`c1`, `c2`) explanations.
- **Post-Generation Output Guards:** Validates assistant outputs with **Numeric** and **Citation** guards and surfaces explicit uncertainty flags (`TARIFF_UNVERIFIED`, `LEVIES_UNVERIFIED`, `POLICY_UNVERIFIED.*`) whenever draft rules apply.
- **Privacy by Minimisation:** Utility account numbers are stored only as a keyed cryptographic hash plus the last four digits, uploaded bill files expire automatically after 90 days, and no names, addresses, or account numbers are sent to the external LLM API.
- **Multilingual Interface:** Supports **English**, **Sinhala**, and **Tamil** across the web UI and Knowledge Centre.

---

## Technology Stack

- **Frontend:** React, TypeScript, Vite (`localhost:5173`)
- **Backend:** Python, FastAPI, SQLAlchemy / Alembic (`localhost:8000`)
- **Database & Vector Store:** PostgreSQL with `pgvector`
- **LLM & Embeddings:** Google Gemini API (or local Ollama runner for offline lab workflows)

---

## Repository Structure

```text
HelaBill/
├── application/        # Full-stack prototype source code (FastAPI backend & React frontend)
├── documents/          # PUCSL regulatory references and plain-language billing explainers
├── experiments/        # Prototype validation logs, multilingual eval benchmark sample, and validator
├── reports/            # PUSL3205 C1 analytical report, references, and declarations
├── screenshots/        # UI and prototype verification screenshots
├── system-design/      # System Design Document (SDD), Mermaid diagrams, API schema, and ADRs
└── README.md           # Project overview and setup guide
```

---

## Quick Start (Local Development)

### 1. Prerequisites
- Python `3.11+` (with `uv` or `pip`)
- Node.js `18+` and `npm`
- PostgreSQL `15+` with the `pgvector` extension enabled
- A Google Gemini API key (`GEMINI_API_KEY`)

### 2. Backend Setup
```bash
cd application/backend
cp .env.example .env   # Configure DATABASE_URL, GEMINI_API_KEY, AUTH_MODE=local, LOCAL_JWT_SECRET, ACCOUNT_REF_PEPPER
uv sync                # Or: pip install -e .
uv run alembic upgrade head
uv run python -m app.rag.cli --explainers
uv run uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup
```bash
cd application/frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## Academic Context & Status

- **Module:** PUSL3205 – Applied Generative AI (University of Plymouth / NSBM Green University)
- **Student ID:** `10965313`
- **Current Status:** Functional local MVP supporting manual and uploaded bill entry, deterministic block-tariff estimation, Knowledge Centre search, and citation-grounded assistant explanations. Official PUCSL tariff schedules remain marked as `draft` pending manual line-by-line verification, and end-to-end multilingual human evaluation is documented as planned work in `reports/` and `experiments/`.
