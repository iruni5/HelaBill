"""Layout detection and field extraction (§5 stages 7–8, confidence formula §5).

Words (from the PDF text layer or OCR) are grouped into lines. Each layout YAML
lists anchors per field and where the value sits relative to its anchor. When
anchors overlap ("Reading Date" inside "Previous Reading Date"), the longest
match wins, so each label is claimed by exactly one field.
"""

from __future__ import annotations

import functools
import hashlib
import hmac
import re
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

import yaml

from app.documents.pages import Word

from .normalise import normalise_category, normalise_text, parse_date, parse_dates, parse_number

LAYOUT_DIR = Path(__file__).parent / "layouts"
FIELD_NAMES = (
    "account_number",
    "period_start",
    "period_end",
    "billing_days",
    "prev_reading",
    "curr_reading",
    "units_kwh",
    "tariff_category",
    "energy_charge",
    "fixed_charge",
    "sscl",
    "arrears",
    "total_payable",
    "due_date",
)
MONEY_FIELDS = ("energy_charge", "fixed_charge", "sscl", "arrears", "total_payable")
REPAIRED_PATTERN_SCORE = Decimal("0.6")
# A money amount with exactly two decimals, with or without thousands separators.
MONEY_AMOUNT_RE = re.compile(
    r"(?<![\d.])\d{1,3}(?:,\d{3})*\.\d{2}(?!\d)|(?<![\d.,])\d+\.\d{2}(?!\d)"
)


@dataclass
class Line:
    page: int
    words: list[Word]
    text: str = ""
    spans: list[tuple[int, int]] = field(default_factory=list)  # char span of each word

    def __post_init__(self) -> None:
        self.words.sort(key=lambda w: w.x0)
        parts: list[str] = []
        pos = 0
        for word in self.words:
            if parts:
                pos += 1
            self.spans.append((pos, pos + len(word.text)))
            parts.append(word.text)
            pos += len(word.text)
        self.text = " ".join(parts)

    def words_in(self, start: int, end: int) -> list[Word]:
        return [
            w for w, (s, e) in zip(self.words, self.spans, strict=True) if s < end and e > start
        ]


@dataclass
class FieldValue:
    name: str
    value: str | None
    raw_text: str | None
    page: int | None
    bbox: dict[str, float] | None
    source_conf: Decimal
    pattern_score: Decimal
    secret: str | None = None  # e.g. HMAC of the account number; never returned by the API


@dataclass
class ExtractionResult:
    layout_id: str
    fields: dict[str, FieldValue]


def group_lines(words: list[Word]) -> list[Line]:
    """Group words into lines by vertical overlap, page by page, top to bottom."""
    lines: list[Line] = []
    for page in sorted({w.page for w in words}):
        candidates = [w for w in words if w.page == page]
        heights = sorted(w.y1 - w.y0 for w in candidates)
        median = heights[len(heights) // 2] if heights else 0
        # Rotated text (watermarks), logos and stamps have boxes far taller than a text
        # line; they would swallow every line they overlap, so they are left out.
        page_words = sorted(
            (w for w in candidates if median == 0 or (w.y1 - w.y0) <= 3 * median),
            key=lambda w: (w.y0, w.x0),
        )
        current: list[Word] = []
        for word in page_words:
            if current:
                ref = current[0]
                height = max(ref.y1 - ref.y0, 1.0)
                centre = (word.y0 + word.y1) / 2
                if abs(centre - (ref.y0 + ref.y1) / 2) > height * 0.6:
                    lines.append(Line(page, current))
                    current = []
            current.append(word)
        if current:
            lines.append(Line(page, current))
    return lines


@functools.lru_cache(maxsize=1)
def load_layouts() -> dict[str, dict[str, Any]]:
    layouts: dict[str, dict[str, Any]] = {}
    for path in sorted(LAYOUT_DIR.glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        layouts[data["id"]] = data
    return layouts


def detect_layout(lines: list[Line]) -> str:
    text = " ".join(line.text for line in lines).lower()
    best_id, best_score = "generic", 0
    for layout_id, layout in load_layouts().items():
        if layout_id == "generic":
            continue
        score = sum(1 for anchor in layout.get("detect_anchors", []) if anchor in text)
        if score >= int(layout.get("anchors_required", 1)) and score > best_score:
            best_id, best_score = layout_id, score
    return best_id


@dataclass(frozen=True)
class _Hit:
    field: str
    line: int
    start: int
    end: int


def _find_anchor_hits(
    lines: list[Line], fields: dict[str, Any]
) -> tuple[dict[str, _Hit], list[_Hit]]:
    candidates: list[_Hit] = []
    for name, spec in fields.items():
        for anchor in spec.get("anchors", []):
            needle = normalise_text(anchor).lower()
            pattern = re.compile(r"(?<![\w])" + re.escape(needle) + r"(?![\w])")
            for index, line in enumerate(lines):
                for match in pattern.finditer(line.text.lower()):
                    candidates.append(_Hit(name, index, match.start(), match.end()))
    accepted: list[_Hit] = []
    for hit in sorted(candidates, key=lambda h: (-(h.end - h.start), h.line, h.start)):
        if any(a.line == hit.line and a.start < hit.end and hit.start < a.end for a in accepted):
            continue
        accepted.append(hit)
    first: dict[str, _Hit] = {}
    for hit in sorted(accepted, key=lambda h: (h.line, h.start)):
        first.setdefault(hit.field, hit)
    return first, accepted


def _right_text(lines: list[Line], hit: _Hit, accepted: list[_Hit]) -> tuple[str, list[Word]]:
    line = lines[hit.line]
    stop = len(line.text)
    for other in accepted:
        if other.line == hit.line and other.start >= hit.end and other is not hit:
            stop = min(stop, other.start)
    words = [
        w for w, (s, _e) in zip(line.words, line.spans, strict=True) if s >= hit.end and s < stop
    ]
    text = " ".join(w.text for w in words).lstrip(":-–= ").strip()
    return text, words


def _below_text(lines: list[Line], hit: _Hit) -> tuple[str, list[Word]]:
    line = lines[hit.line]
    anchor_words = line.words_in(hit.start, hit.end)
    if not anchor_words or hit.line + 1 >= len(lines):
        return "", []
    x0, x1 = anchor_words[0].x0, anchor_words[-1].x1
    below = lines[hit.line + 1]
    if below.page != line.page:
        return "", []
    width = max(x1 - x0, 1.0)
    words = [w for w in below.words if w.x1 > x0 - width * 0.5 and w.x0 < x1 + width * 0.5]
    return " ".join(w.text for w in words).strip(), words


def _bbox(words: list[Word]) -> dict[str, float] | None:
    if not words:
        return None
    return {
        "x0": round(min(w.x0 for w in words), 1),
        "y0": round(min(w.y0 for w in words), 1),
        "x1": round(max(w.x1 for w in words), 1),
        "y1": round(max(w.y1 for w in words), 1),
        "page_width": round(words[0].page_width, 1),
        "page_height": round(words[0].page_height, 1),
    }


def _source_conf(words: list[Word]) -> Decimal:
    """1.0 for a trusted text layer; for OCR, the confidence of the value itself.

    Deliberately stricter than a plain mean (§5): punctuation and unit words such
    as ":" or "kWh" are usually read confidently and would hide a doubtful digit,
    so for values containing digits we take the MINIMUM over the digit-bearing
    words. See docs/adr/0005-extraction-confidence.md.
    """
    confs = [w.conf for w in words if w.conf is not None]
    if not words or len(confs) < len(words):
        return Decimal(1) if words and not confs else Decimal("0.5")
    digit_confs = [w.conf for w in words if w.conf is not None and any(c.isdigit() for c in w.text)]
    value = min(digit_confs) if digit_confs else sum(confs) / len(confs)
    return (Decimal(str(value)) / 100).quantize(Decimal("0.001"), ROUND_HALF_UP)


def _parse(kind: str, text: str, pepper: bytes) -> tuple[str | list[str] | None, bool, str | None]:
    """Return (value, repaired, secret)."""
    if kind == "date":
        parsed = parse_date(text)
        return (parsed.isoformat() if parsed else None), False, None
    if kind == "date_range":
        dates = parse_dates(text)
        return ([d.isoformat() for d in dates[:2]] if len(dates) >= 2 else None), False, None
    if kind == "category":
        return normalise_category(text), False, None
    if kind == "account":
        digits = "".join(ch for ch in normalise_text(text) if ch.isdigit())
        if len(digits) < 6:
            return None, False, None
        secret = hmac.new(pepper, digits.encode(), hashlib.sha256).hexdigest()
        return f"****{digits[-4:]}", False, secret
    if kind == "money":
        # Prefer a properly formatted amount ("1,336.60"): OCR noise between the label and
        # the value often contains stray digits ("Total Payable / 7 ff : 1,336.60").
        amount = MONEY_AMOUNT_RE.search(normalise_text(text))
        if amount:
            return str(Decimal(amount.group().replace(",", ""))), False, None
    parsed_number = parse_number(text)
    if parsed_number is None:
        return None, False, None
    number, repaired = parsed_number
    if kind == "int":
        if number != number.to_integral_value() or number < 0:
            return None, repaired, None
        return str(int(number)), repaired, None
    if kind == "money":
        return str(number.quantize(Decimal("0.01"), ROUND_HALF_UP)), repaired, None
    # "number": kWh with at most two decimals
    if number < 0:
        return None, repaired, None
    return (
        str(int(number)) if number == number.to_integral_value() else str(number),
        repaired,
        None,
    )


def extract_fields(
    words: list[Word], *, pepper: bytes, layout_id: str | None = None
) -> ExtractionResult:
    lines = group_lines(words)
    chosen = layout_id or detect_layout(lines)
    layout = load_layouts()[chosen]
    specs: dict[str, Any] = layout["fields"]
    hits, accepted = _find_anchor_hits(lines, specs)
    found: dict[str, FieldValue] = {}
    # Combined date ranges run last so a dedicated date field takes precedence.
    ordered = sorted(specs.items(), key=lambda item: item[1].get("type") == "date_range")

    for name, spec in ordered:
        hit = hits.get(name)
        if hit is None:
            continue
        position = spec.get("position", "right")
        attempts = []
        if position in ("right", "right_or_below"):
            attempts.append(_right_text(lines, hit, accepted))
        if position in ("below", "right_or_below"):
            attempts.append(_below_text(lines, hit))
        for text, value_words in attempts:
            if not text:
                continue
            value, repaired, secret = _parse(spec.get("type", "text"), text, pepper)
            if value is None:
                continue
            page = lines[hit.line].page
            source_conf = _source_conf(value_words)
            pattern = spec.get("pattern")
            targets = spec.get("targets") or [name]
            values = value if isinstance(value, list) else [value]
            for target, item in zip(targets, values, strict=False):
                score = Decimal(1)
                if repaired or (pattern and not re.fullmatch(pattern, item)):
                    score = REPAIRED_PATTERN_SCORE
                if target in found and found[target].value is not None:
                    continue  # a dedicated field anchor beats a combined range
                found[target] = FieldValue(
                    name=target,
                    value=item,
                    raw_text=None if secret else text[:200],
                    page=page,
                    bbox=_bbox(value_words),
                    source_conf=source_conf,
                    pattern_score=score,
                    secret=secret,
                )
            break

    return ExtractionResult(layout_id=chosen, fields=found)
