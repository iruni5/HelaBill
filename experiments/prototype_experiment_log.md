# HelaBill — Prototype Experiment & Validation Log

> **Status Note:** All entries below record local prototype verification runs conducted during development. End-to-end human evaluation across all three languages has not yet been executed and remains planned work (see Section 3 of the C1 Analytical Report).

---

## Experiment 1: Explainer Document Ingestion & Hybrid Retrieval Check
- **Date:** 2 December 2026
- **Objective:** Verify that plain-language billing explainers ingest cleanly into PostgreSQL (`pgvector`) and retrieve relevant passages for domestic billing terminology queries.
- **Setup:**
  - Command: `uv run python -m app.rag.cli --explainers`
  - Documents indexed: `helabill-how-calculated`, `helabill-reading-your-bill`
  - Retrieval mode: Hybrid dense vector + keyword search
- **Observed Outcome:**
  - Both explainer documents ingested cleanly (`status: ingested`).
  - Querying *"What is the fixed charge?"* surfaced `c2` (*Reading your electricity bill*) and `c1` (*How HelaBill calculates a domestic bill*) in the top retrieved passages.
- **Limitation Noted:** Official PUCSL tariff tables remain machine-extracted drafts (`LK-DOMESTIC-2026-05-11`) pending manual line-by-line verification.

---

## Experiment 2: Deterministic Tariff Engine & Unverified Flag Propagation
- **Date:** 2 December 2026
- **Objective:** Verify exact `Decimal` block-tariff calculation and warning flag propagation across a 30-day billing period crossing the `60 kWh` and `90 kWh` domestic boundaries.
- **Test Inputs:**
  - Case A (Calculator Quick Estimate): `120 kWh`, 30-day cycle, tariff `LK-DOMESTIC-2026-05-11` (draft)
  - Case B (Bill Details Comparison): `105 kWh`, `2 Nov – 2 Dec 2026` (30 days), printed total `Rs 501.94`
- **Observed Outcome:**
  - **Case A (`120 kWh`):** Partitioned into `0–60 kWh` (`60 × Rs 14.00 = Rs 840.00`), `61–90 kWh` (`30 × Rs 20.00 = Rs 600.00`), `91–120 kWh` (`30 × Rs 28.00 = Rs 840.00`), plus `Fixed charge = Rs 1,000.00`, producing exact total `Rs 3,280.00` with `Estimate` badge and draft disclaimers.
  - **Case B (`105 kWh`):** Calculated `Rs 2,860.00` vs. printed `Rs 501.94` (`Difference: -Rs 2,358.06`), clearly surfacing unverified tariff, SSCL levy, fixed-charge rule, and line-rounding notices rather than presenting the figure as official.

---

## Experiment 3: Grounded Assistant Narration & Guardrail Verification
- **Date:** 2 December 2026
- **Objective:** Confirm that the Assistant explains active bill figures without hallucinating unverified official status or leaking customer PII.
- **Prompt Tested:** `"What is the fixed charge?"` (attached to `2026-11-02` to `2026-12-02`, `105.00 kWh` bill)
- **Observed Outcome:**
  - The assistant defined the fixed charge with inline citation `c2`, stated HelaBill's block rule with `c1`, quoted exact engine outputs (`Fixed charge: Rs. 1000.00 (estimated)`, `Tariff version used: LK-DOMESTIC-2026-05-11`), and appended explicit `TARIFF_UNVERIFIED`, `LEVIES_UNVERIFIED`, and `POLICY_UNVERIFIED.*` disclosures.
  - No customer name, address, or full account number was included in the assistant context.