"""OCR / extraction benchmark (blueprint §5 "Benchmark", Milestone 6 exit gate).

Runs the real extraction pipeline on synthetic bills with ground truth and reports
per-field exact-match accuracy and the SILENT ERROR RATE (a wrong value marked
``ok``) on the key money and unit fields. Target: silent error rate ≤ 1 %.

PowerShell, from application\\HelaBill\\backend:
    uv run python ..\\tools\\synth_bills\\generate.py --count 60
    uv run python ..\\eval\\ocr\\benchmark.py
Photo kinds need Tesseract; without it they are reported as "skipped (OCR unavailable)".
Results are written to eval/results/ocr-<date>.json.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

KEY_FIELDS = ("units_kwh", "prev_reading", "curr_reading", "energy_charge", "fixed_charge",
              "total_payable")


def main() -> None:
    from app.core.config import get_settings
    from app.ocr.tesseract import OcrUnavailable
    from app.services.extraction import run_pipeline, score_fields

    settings = get_settings()
    folder = ROOT / "data" / "synthetic" / "out"
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    stats: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    skipped: dict[str, int] = defaultdict(int)
    for item in manifest:
        truth = json.loads((folder / item["truth"]).read_text(encoding="utf-8"))
        data = (folder / item["file"]).read_bytes()
        mime = "application/pdf" if item["file"].endswith(".pdf") else "image/jpeg"
        try:
            outcome = run_pipeline(data, mime, settings)
        except OcrUnavailable:
            skipped[item["kind"]] += 1
            continue
        rows, _ = score_fields(outcome.fields)
        kind = stats[item["kind"]]
        kind["files"] += 1
        for row in rows:
            name = row["field_name"]
            expected = truth.get(name)
            if name == "account_number" and expected:
                expected = "****" + expected[-4:]
            correct = row["value"] == expected
            kind[f"{name}:total"] += 1
            kind[f"{name}:correct"] += int(correct)
            if name in KEY_FIELDS:
                kind["key:total"] += 1
                kind["key:silent_errors"] += int(not correct and row["status"] == "ok")
                kind["key:flagged"] += int(row["status"] != "ok")
    report = {"generated_at": datetime.now(UTC).isoformat(), "kinds": {}, "skipped": dict(skipped)}
    for kind, values in stats.items():
        fields = sorted({k.split(":")[0] for k in values if k.endswith(":total")} - {"key"})
        report["kinds"][kind] = {
            "files": values["files"],
            "field_accuracy": {f: round(values[f"{f}:correct"] / values[f"{f}:total"], 4)
                               for f in fields},
            "key_silent_error_rate": round(values["key:silent_errors"] / max(1, values["key:total"]), 4),
            "key_flagged_for_review_rate": round(values["key:flagged"] / max(1, values["key:total"]), 4),
        }
    out = ROOT / "eval" / "results" / f"ocr-{datetime.now(UTC):%Y-%m-%d}.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
