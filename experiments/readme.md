# Experiments

This folder contains local prototype validation logs, illustrative evaluation benchmark items, and dataset validation utilities supporting **HelaBill**'s evaluation design and critical reflection (Sections 3 and 5 of the PUSL3205 C1 Analytical Report).

## Contents
- `experiment-log.md` – Record of local prototype verification runs covering explainer ingestion (`app.rag.cli`), deterministic block-tariff calculations (`LK-DOMESTIC-2026-05-11`), unverified warning propagation, and grounded Assistant responses.
- `eval-dataset-sample.json` – Illustrative multilingual evaluation items (`en`, `si`, `ta`) spanning routine billing terminology, `60 kWh` block boundaries, unanswerable/unverified rules, ambiguous queries, and adversarial prompts.
- `validate_eval_dataset.py` – Lightweight Python script that checks schema completeness, unique item IDs, allowed language codes, and category coverage for `eval-dataset-sample.json`.

## Running the Dataset Validator
From the repository root, run:

```bash
python experiments/validate_eval_dataset.py
```

## Scope & Integrity Note
- All prototype runs documented here reflect local development verification (`AUTH_MODE=local`, draft tariff schedules) and do **not** represent completed human or large-scale benchmark evaluation.
- Sinhala (`EVAL-SI-01`) and Tamil (`EVAL-TA-01`) sample items are marked `"native_speaker_reviewed": false` until reviewed by native speakers in line with Section 3.2 of the report.
