"""Generate synthetic bills: PDFs, clean photos, degraded photos + truth JSON.

Usage (PowerShell, from application\\HelaBill\\backend so the venv has the deps):
    uv run python ..\\tools\\synth_bills\\generate.py --count 60
Output goes to data/synthetic/out (git-ignored).
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from synth import ROOT, make_bill, photo_from_pdf  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=60, help="total files (split in thirds)")
    parser.add_argument("--out", default=str(ROOT / "data" / "synthetic" / "out"))
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    per_kind = max(1, args.count // 3)
    manifest = []
    for i in range(per_kind):
        seed = args.seed + i
        bill = make_bill(seed)
        rng = random.Random(seed * 7)
        files = {
            "pdf": (f"bill_{i:03d}.pdf", bill.pdf),
            "photo_clean": (f"bill_{i:03d}_clean.jpg", photo_from_pdf(bill.pdf, rng, degraded=False)),
            "photo_degraded": (f"bill_{i:03d}_degraded.jpg",
                               photo_from_pdf(bill.pdf, rng, degraded=True)),
        }
        for kind, (name, data) in files.items():
            (out / name).write_bytes(data)
            manifest.append({"file": name, "kind": kind, "truth": f"bill_{i:03d}.json"})
        (out / f"bill_{i:03d}.json").write_text(json.dumps(bill.truth, indent=2), encoding="utf-8")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"wrote {len(manifest)} files to {out}")


if __name__ == "__main__":
    main()
