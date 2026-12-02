# ADR-002: Privacy Minimisation and External LLM Context Boundary

- **Status:** Accepted
- **Context:** Domestic electricity bills contain sensitive personal data (consumer name, home address, utility account number, and occupancy-revealing consumption patterns), while the assistant relies on a hosted third-party LLM API (Google Gemini) subject to Sri Lanka's Personal Data Protection Act, No. 9 of 2022 (as amended in 2025).
- **Decision:**
  1. Never store full utility account numbers in plaintext; store only a keyed cryptographic hash (`ACCOUNT_REF_PEPPER`) plus the last four digits.
  2. Never transmit names, addresses, or account numbers to the LLM API—pass only billing period dates, consumed units (`kWh`), tariff version, and calculated line items.
  3. Automatically delete uploaded bill images/PDFs after 90 days and allow full user-initiated data erasure.
- **Consequences:**
  - *Positive:* Reduces cross-border PII exposure and aligns system design with PDPA data-minimisation and storage-limitation principles.
  - *Trade-offs:* The assistant cannot answer account-specific administrative queries (e.g., outstanding arrears or customer registration details) and must direct users to CEB/LECO for account-level records.