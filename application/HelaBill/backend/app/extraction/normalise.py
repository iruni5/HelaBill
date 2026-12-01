"""Text normalisation (§5 stage 6).

* Unicode NFC; Sinhala and Tamil digits → ASCII digits.
* Thousands separators removed in numbers.
* Common OCR confusions fixed ONLY inside numeric fields (O→0, l/I→1, S→5, B→8).
  A repaired value reports ``repaired=True`` so its confidence is lowered.
* Dates in DD/MM/YYYY, YYYY-MM-DD, DD.MM.YY (and DD-MM-YYYY) formats.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from decimal import Decimal, InvalidOperation

# Sinhala Lith digits U+0DE6–0DEF and Tamil digits U+0BE6–0BEF.
_DIGITS = {**{0x0DE6 + i: str(i) for i in range(10)}, **{0x0BE6 + i: str(i) for i in range(10)}}
_OCR_FIXES = str.maketrans(
    {
        "O": "0",
        "o": "0",
        "D": "0",
        "l": "1",
        "I": "1",
        "|": "1",
        "S": "5",
        "s": "5",
        "B": "8",
        "Z": "2",
    }
)

NUMBER_RE = re.compile(r"-?\d[\d,]*(?:\.\d+)?")
DATE_RES = [
    (re.compile(r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b"), "ymd"),
    (re.compile(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})\b"), "dmy"),
    (re.compile(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{2})\b"), "dmy2"),
]


def normalise_text(text: str) -> str:
    return unicodedata.normalize("NFC", text).translate(_DIGITS).strip()


# A numeric-looking token: digits plus letters OCR confuses with digits. It must not
# start inside a word ("Rs", "Units"); no trailing look-ahead, so "45kWh" → "45".
_TOKEN_RE = re.compile(r"(?<![A-Za-z])-?[\dOoDlI|SsBZ][\dOoDlI|SsBZ,]*(?:\.[\dOoDlI|SsBZ]+)?")


def parse_number(text: str, *, allow_repair: bool = True) -> tuple[Decimal, bool] | None:
    """Return the first number in ``text`` as (Decimal, repaired) or None.

    The whole numeric-looking token is considered, so "12O5" becomes 1205
    (repaired) instead of being silently truncated to 12. Letters are only
    repaired inside a token that already contains a digit.
    """
    clean = normalise_text(text)
    for token in _TOKEN_RE.finditer(clean):
        candidate = token.group()
        if not any(ch.isdigit() for ch in candidate):
            continue
        if NUMBER_RE.fullmatch(candidate):
            return _to_decimal(candidate, repaired=False)
        if not allow_repair:
            break
        fixed = candidate.translate(_OCR_FIXES)
        if NUMBER_RE.fullmatch(fixed):
            return _to_decimal(fixed, repaired=True)
    match = NUMBER_RE.search(clean)
    if match is None:
        return None
    return _to_decimal(match.group(), repaired=False)


def _to_decimal(raw: str, *, repaired: bool) -> tuple[Decimal, bool] | None:
    try:
        return Decimal(raw.replace(",", "")), repaired
    except InvalidOperation:
        return None


def parse_date(text: str) -> date | None:
    clean = normalise_text(text)
    for pattern, kind in DATE_RES:
        match = pattern.search(clean)
        if not match:
            continue
        a, b, c = (int(g) for g in match.groups())
        try:
            if kind == "ymd":
                return date(a, b, c)
            year = c if kind == "dmy" else 2000 + c
            return date(year, b, a)
        except ValueError:
            continue
    return None


def parse_dates(text: str) -> list[date]:
    """All dates in ``text`` (in order), e.g. for "12/10/2026 - 11/11/2026"."""
    clean = normalise_text(text)
    found: list[tuple[int, date]] = []
    taken: list[tuple[int, int]] = []
    for pattern, _kind in DATE_RES:
        for match in pattern.finditer(clean):
            span = match.span()
            if any(s < span[1] and span[0] < e for s, e in taken):
                continue
            parsed = parse_date(match.group())
            if parsed:
                found.append((span[0], parsed))
                taken.append(span)
    return [d for _, d in sorted(found)]


CATEGORY_ALIASES = {
    "DOMESTIC": "DOMESTIC",
    "D-1": "DOMESTIC",
    "D1": "DOMESTIC",
    "D 1": "DOMESTIC",
    "HOUSEHOLD": "DOMESTIC",
    "ගෘහස්ථ": "DOMESTIC",
    "வீட்டு": "DOMESTIC",
}
KNOWN_CATEGORIES = {"DOMESTIC"}


def normalise_category(text: str) -> str | None:
    clean = normalise_text(text).upper().replace("–", "-")
    for alias, value in CATEGORY_ALIASES.items():
        if alias.upper() in clean:
            return value
    return None
