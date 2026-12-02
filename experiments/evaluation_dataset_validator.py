"""Validate structure and coverage of the HelaBill evaluation benchmark sample."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

REQUIRED_FIELDS = {
    "id",
    "language",
    "category",
    "question",
    "requires_bill_context",
    "expected_behavior",
    "expected_source_keys",
    "reference_notes",
}

ALLOWED_LANGUAGES = {"en", "si", "ta"}


def main() -> None:
    dataset_path = Path(__file__).with_name("eval-dataset-sample.json")
    payload = json.loads(dataset_path.read_text(encoding="utf-8"))
    items = payload.get("items", [])

    if not items:
        raise SystemExit("Dataset contains no evaluation items.")

    seen_ids: set[str] = set()
    lang_counts: Counter[str] = Counter()
    category_counts: Counter[str] = Counter()

    for idx, item in enumerate(items, start=1):
        missing = REQUIRED_FIELDS - item.keys()
        if missing:
            raise SystemExit(f"Item #{idx} is missing required fields: {sorted(missing)}")

        item_id = item["id"]
        if item_id in seen_ids:
            raise SystemExit(f"Duplicate item ID detected: {item_id}")
        seen_ids.add(item_id)

        lang = item["language"]
        if lang not in ALLOWED_LANGUAGES:
            raise SystemExit(f"Unsupported language '{lang}' in {item_id}")

        lang_counts[lang] += 1
        category_counts[item["category"]] += 1

    print(f"Validated {len(items)} evaluation items in {dataset_path.name}.")
    print("By language:", dict(lang_counts))
    print("By category:", dict(category_counts))


if __name__ == "__main__":
    main()