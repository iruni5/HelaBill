# ADR 0005: Conservative OCR confidence

**Status:** accepted · **Date:** 2026-11-29

§5 defines `source_conf` as the mean Tesseract word confidence. In testing, punctuation and unit
words (":", "kWh") are read with high confidence and lift the mean. A doubtful digit
(confidence 55) inside "Units : 45 kWh" scored 0.823, which is close to "ok".

**Decision:** for values that contain digits, `source_conf` is the **minimum** confidence over the
digit-bearing words. Otherwise it is the mean. Everything else in the formula
(`min(source_conf, pattern_score) × check_factor`, threshold 0.90) is unchanged.

**Why:** the blueprint's acceptance metric is the *silent error rate* (wrong value shown as `ok`).
A stricter score sends more values to review, which is acceptable. A confident wrong value is not.
