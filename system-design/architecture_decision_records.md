# ADR-001: Hybrid RAG + Deterministic Tariff Engine with Output Guards

- **Status:** Accepted (Prototype Implemented)
- **Context:** Sri Lankan domestic electricity tariffs use tiered consumption blocks (`0–60 kWh`, `61–90 kWh`, `91–120 kWh`, etc.) and have been revised multiple times between 2025 and 2026 by PUCSL. An LLM alone can miscalculate block arithmetic or hallucinate outdated rates, while fine-tuning requires retraining after every tariff revision.
- **Decision:**
  1. Delegate all monetary calculations to a deterministic Python tariff engine using `Decimal` arithmetic and versioned database tariff schedules.
  2. Use hybrid Retrieval-Augmented Generation (vector + keyword search) over curated PUCSL documents and plain-language explainers to supply citable regulatory context.
  3. Enforce post-generation **Numeric** and **Citation** guards before displaying any assistant reply, and tag unverified tariff versions as **Estimates**.
- **Consequences:**
  - *Positive:* Zero arithmetic hallucination from the LLM; new tariff decisions can be added as data/documents without model retraining; every official claim links to a verifiable passage.
  - *Trade-offs:* Higher engineering complexity, added retrieval/guard latency, and strict dependence on timely ingestion and manual verification of official PUCSL schedules.