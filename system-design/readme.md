# System Design

This folder documents the architectural design, data flow, and engineering trade-offs for **HelaBill**.

## Contents
- System design specification detailing the hybrid architecture (LLM explanation layer, deterministic tariff engine, retrieval-augmented generation, and output guards).
- Architecture and data-flow diagrams (`diagrams/`).
- Data model, tariff versioning, and privacy boundary specifications (no PII sent to the assistant; draft tariffs explicitly flagged as estimates).

## Key Design Principles
- **Separation of Calculation and Generation:** Monetary totals and block breakdowns come from deterministic tariff logic rather than LLM generation.
- **Traceability and Guardrails:** Official claims map to retrieved source passages, and unverified tariff rules or levies surface explicit warnings.
- **Privacy by Minimisation:** Stored originals follow retention rules, account numbers are hashed/masked, and only non-identifying bill context is passed to the assistant.
