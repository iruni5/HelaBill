"""Post-generation guards (§7 "Guards").

* Numeric guard: every LKR amount, kWh value and percentage in the answer must
  equal (after normalising) a number from a tool result, the bill context or the
  user's own question.
* Citation guard: ``[cN]`` markers must point at chunks retrieved in this turn;
  sentences that make official/regulatory claims without a valid citation are
  removed.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any

_NUM = r"(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
MONEY_RE = re.compile(rf"(?:Rs\.?|LKR|රු\.?|ரூ\.?)\s*{_NUM}|{_NUM}\s*(?:rupees|LKR)", re.I)
UNIT_RE = re.compile(rf"{_NUM}\s*(?:kWh|kwh|units?\b|ඒකක|அலகு)", re.I)
PCT_RE = re.compile(rf"{_NUM}\s*(?:%|percent\b|ප්‍රතිශත)", re.I)
ANY_NUM_RE = re.compile(r"-?\d[\d,]*(?:\.\d+)?")
CITATION_RE = re.compile(r"\[(c\d+)\]")
OFFICIAL_RE = re.compile(
    r"\b(PUCSL|Public Utilities Commission|Electricity Act|regulat\w*|gazette|tariff decision|"
    r"officially|by law|legally)\b|පොදු උපයෝගිතා|පනත|ஆணைக்குழு|சட்டம்",
    re.I,
)
UNVERIFIED_NOTE = "I couldn't verify that figure."
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


def normalise_number(raw: str) -> str | None:
    try:
        value = Decimal(raw.replace(",", ""))
    except InvalidOperation:
        return None
    value = abs(value)
    normalised = value.normalize()
    return format(normalised, "f")


def collect_numbers(*sources: Any) -> set[str]:
    """Every number appearing anywhere in the given values (JSON-walked)."""
    found: set[str] = set()
    for source in sources:
        text = source if isinstance(source, str) else json.dumps(source, default=str)
        for match in ANY_NUM_RE.findall(text):
            number = normalise_number(match)
            if number is not None:
                found.add(number)
    return found


def figures_in(text: str) -> list[str]:
    figures: list[str] = []
    for pattern in (MONEY_RE, UNIT_RE, PCT_RE):
        for match in pattern.finditer(text):
            raw = next(g for g in match.groups() if g)
            number = normalise_number(raw)
            if number is not None:
                figures.append(number)
    return figures


def unverified_figures(text: str, allowed: set[str]) -> list[str]:
    return [f for f in figures_in(text) if f not in allowed]


@dataclass
class GuardReport:
    text: str
    numeric_removed: int = 0
    citations_removed: int = 0
    cited_ids: list[str] = field(default_factory=list)


def _sentences(line: str) -> list[str]:
    return [s for s in SENTENCE_SPLIT.split(line) if s]


def drop_unverified_sentences(text: str, allowed: set[str]) -> tuple[str, int]:
    removed = 0
    out_lines = []
    for line in text.splitlines():
        kept = []
        for sentence in _sentences(line):
            if unverified_figures(sentence, allowed):
                removed += 1
            else:
                kept.append(sentence)
        if kept or not line.strip():
            out_lines.append(" ".join(kept))
    result = "\n".join(out_lines).strip()
    if removed:
        result = f"{result}\n\n{UNVERIFIED_NOTE}".strip()
    return result, removed


def apply_citation_guard(text: str, valid_ids: set[str]) -> GuardReport:
    removed = 0
    cited: list[str] = []
    out_lines = []
    for line in text.splitlines():
        kept = []
        for sentence in _sentences(line):
            markers = CITATION_RE.findall(sentence)
            good = [m for m in markers if m in valid_ids]
            bad = [m for m in markers if m not in valid_ids]
            for marker in bad:
                sentence = sentence.replace(f"[{marker}]", "")
            if OFFICIAL_RE.search(sentence) and not good:
                removed += 1
                continue
            for marker in good:
                if marker not in cited:
                    cited.append(marker)
            kept.append(sentence.rstrip())
        if kept or not line.strip():
            out_lines.append(" ".join(kept))
    return GuardReport(
        text="\n".join(out_lines).strip(), citations_removed=removed, cited_ids=cited
    )
