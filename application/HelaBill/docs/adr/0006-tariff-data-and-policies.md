# ADR 0006: Tariff data provenance and draft use in development

**Status:** accepted · **Date:** 2026-11-29

- `data/tariffs/LK-DOMESTIC-{2025-10-15,2026-04-01,2026-05-11}.yaml` were **machine-extracted** on
  2026-11-29 from the official PUCSL Annex 2 PDFs. PyMuPDF word positions were used, and the
  x-coordinates were checked so each number belongs to the right column. The source URL and the
  PDF's SHA-256 are recorded. They are `draft` until the user checks every line
  (blueprint §6 checklist).
- The 2026-04-01 start date comes from the blueprint, not from the PDF.
- SSCL/levies are not in the tables, so `levies: []` plus the advisory `LEVIES_UNVERIFIED`.
  Every result says levies are not included.
- All five billing policies are UNVERIFIED. Results report `POLICY_UNVERIFIED.<name>` whenever an
  unverified policy affects them, and are then `is_estimate = true`.
- `TARIFF_ALLOW_DRAFT=true` (development only, refused in production) lets the app use these
  drafts so it is usable now. Every result then carries `TARIFF_UNVERIFIED`.
- The engine's own golden cases use clearly labelled **fixture** tariffs (round, made-up rates).
  Golden cases for the real PUCSL rates are pending verification.
