"""Pure unit tests: normaliser, text-layer detector, extractor, validators, confidence,
chunker, RRF and assistant guards (§9 "Unit (backend)")."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.assistant.guards import (
    UNVERIFIED_NOTE,
    apply_citation_guard,
    collect_numbers,
    drop_unverified_sentences,
    figures_in,
    unverified_figures,
)
from app.documents.pages import Word, assess_text_layer
from app.extraction.extractor import extract_fields, group_lines
from app.extraction.normalise import (
    normalise_category,
    normalise_text,
    parse_date,
    parse_dates,
    parse_number,
)
from app.extraction.validation import run_checks, score, status_for
from app.rag.chunker import approx_tokens, chunk_pages, table_to_lines
from app.rag.retriever import rrf

# ------------------------------------------------------------------ normaliser


def test_sinhala_and_tamil_digits_become_ascii() -> None:
    assert normalise_text("෧෨෩") == "123"  # Sinhala Lith digits
    assert normalise_text("௧௨௩") == "123"  # Tamil digits


@pytest.mark.parametrize(
    ("text", "value", "repaired"),
    [
        ("1,234.50", "1234.50", False),
        ("Rs. 4,512.37", "4512.37", False),
        ("12O5", "1205", True),
        ("l45", "145", True),
        ("S0", "50", True),
        ("-12", "-12", False),
        ("45kWh", "45", False),
        ("Units: 145 kWh", "145", False),
    ],
)
def test_parse_number(text: str, value: str, repaired: bool) -> None:
    result = parse_number(text)
    assert result == (Decimal(value), repaired)


def test_parse_number_rejects_text_without_digits() -> None:
    assert parse_number("Domestic") is None
    assert parse_number("12O5", allow_repair=False) == (Decimal(12), False)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("11/11/2026", date(2026, 11, 11)),
        ("2026-11-11", date(2026, 11, 11)),
        ("11.11.26", date(2026, 11, 11)),
        ("31/02/2026", None),
        ("no date", None),
    ],
)
def test_parse_date(text: str, expected: date | None) -> None:
    assert parse_date(text) == expected


def test_parse_date_range() -> None:
    assert parse_dates("12/10/2026 - 11/11/2026") == [date(2026, 10, 12), date(2026, 11, 11)]


@pytest.mark.parametrize("text", ["D-1 Domestic", "d1", "Household", "ගෘහස්ථ"])
def test_category_aliases(text: str) -> None:
    assert normalise_category(text) == "DOMESTIC"


def test_unknown_category() -> None:
    assert normalise_category("GP-1 General") is None


# ------------------------------------------------------------------ text layer


def test_usable_text_layer() -> None:
    text = "Account No 1234567890 Previous Reading 1200 Present Reading 1345 Units 145 kWh Total"
    assert assess_text_layer(text, 0.0) == (True, [])


def test_gibberish_legacy_font_is_not_usable() -> None:
    # Legacy (non-Unicode) Sinhala fonts extract as Latin-1 letters: caught by the anchor rule.
    usable, reasons = assess_text_layer("ÐÑÒÓÔ ÕÖ×ØÙ ÚÛÜÝÞ ßàáâã " * 5, 0.0)
    assert not usable and reasons == ["no_bill_anchors"]


def test_private_use_glyphs_are_unexpected_characters() -> None:
    usable, reasons = assess_text_layer("units reading kWh " * 3 + "" * 20, 0.0)
    assert not usable and reasons == ["unexpected_characters"]


def test_scanned_page_is_not_usable() -> None:
    usable, reasons = assess_text_layer("units reading " * 5, 0.95)
    assert not usable and "full_page_scan" in reasons


# ------------------------------------------------------------------ extractor


def _w(text: str, x: float, y: float, conf: float | None = None) -> Word:
    return Word(text, x, y, x + 8 * len(text), y + 10, 1, 600, 800, conf)


def _line(y: float, *tokens: str, conf: float | None = None) -> list[Word]:
    words, x = [], 20.0
    for token in tokens:
        words.append(_w(token, x, y, conf))
        x += 8 * len(token) + 6
    return words


def test_overlapping_anchors_go_to_the_longest_match() -> None:
    words = (
        _line(10, "Previous", "Reading", "Date", ":", "12/10/2026")
        + _line(30, "Present", "Reading", "Date", ":", "11/11/2026")
        + _line(50, "Previous", "Reading", ":", "1200")
        + _line(70, "Present", "Reading", ":", "1345")
        + _line(90, "Units", "Consumed", ":", "145", "kWh")
    )
    result = extract_fields(words, pepper=b"x", layout_id="ceb_ebill_v1")
    values = {k: v.value for k, v in result.fields.items()}
    assert values["period_start"] == "2026-10-12"
    assert values["period_end"] == "2026-11-11"
    assert values["prev_reading"] == "1200"
    assert values["curr_reading"] == "1345"
    assert values["units_kwh"] == "145"


def test_two_fields_on_one_line_do_not_bleed() -> None:
    words = _line(10, "Previous", "Reading", "1200", "Present", "Reading", "1345")
    values = {
        k: v.value
        for k, v in extract_fields(words, pepper=b"x", layout_id="ceb_ebill_v1").fields.items()
    }
    assert (values["prev_reading"], values["curr_reading"]) == ("1200", "1345")


def test_value_below_anchor_and_repaired_value_scores_lower() -> None:
    words = _line(10, "Units") + _line(26, "l45")
    field = extract_fields(words, pepper=b"x", layout_id="ceb_ebill_v1").fields["units_kwh"]
    assert field.value == "145"
    assert field.pattern_score == Decimal("0.6")


def test_watermark_word_does_not_merge_lines() -> None:
    words = _line(10, "Fixed", "Charge", ":", "210.00") + _line(
        30, "Total", "Payable", ":", "499.18"
    )
    giant = Word("SYNTHETIC", 10, 5, 300, 400, 1, 600, 800)
    lines = group_lines([*words, giant])
    assert [line.text for line in lines] == ["Fixed Charge : 210.00", "Total Payable : 499.18"]


def test_account_number_is_masked_and_hashed() -> None:
    words = _line(10, "Account", "No", ":", "1234", "567", "890")
    field = extract_fields(words, pepper=b"pepper", layout_id="ceb_ebill_v1").fields[
        "account_number"
    ]
    assert field.value == "****7890"
    assert field.raw_text is None
    assert field.secret and "1234567890" not in field.secret


def test_layout_detection_falls_back_to_generic() -> None:
    words = _line(10, "Consumption", "145")
    assert extract_fields(words, pepper=b"x").layout_id == "generic"


# ------------------------------------------------------------------ validation + confidence


def _checks(**values: str | None) -> dict[str, bool]:
    return {c.rule: c.passed for c in run_checks(values)}


def test_readings_rule_and_rollover() -> None:
    assert _checks(prev_reading="1200", curr_reading="1345", units_kwh="145")[
        "readings_match_units"
    ]
    assert not _checks(prev_reading="1200", curr_reading="1345", units_kwh="140")[
        "readings_match_units"
    ]
    assert _checks(prev_reading="99950", curr_reading="30", units_kwh="80")["readings_match_units"]


def test_period_rules() -> None:
    assert _checks(period_start="2026-10-12", period_end="2026-11-11", billing_days="30")[
        "period_sane"
    ]
    assert not _checks(period_start="2026-10-12", period_end="2026-11-11", billing_days="29")[
        "period_sane"
    ]
    assert not _checks(period_start="2026-11-11", period_end="2026-10-12")["period_sane"]
    assert not _checks(period_start="2026-01-01", period_end="2026-03-31")["period_sane"]  # unusual


def test_total_due_category_units_rules() -> None:
    checks = _checks(
        total_payable="2560.00",
        energy_charge="1860.00",
        fixed_charge="400.00",
        sscl="300.00",
        period_end="2026-11-11",
        due_date="2026-11-01",
        tariff_category="GP",
        units_kwh="4000",
    )
    assert checks == {
        "total_adds_up": True,
        "due_after_period": False,
        "category_known": False,
        "units_plausible": False,
    }
    assert not _checks(total_payable="9999.00", energy_charge="1.00", fixed_charge="1.00")[
        "total_adds_up"
    ]


def test_confidence_formula_and_thresholds() -> None:
    assert score(Decimal("0.95"), Decimal(1), False) == Decimal("0.950")
    assert score(Decimal("0.95"), Decimal(1), True) == Decimal("0.475")
    assert score(Decimal(1), Decimal("0.6"), False) == Decimal("0.600")
    assert status_for(Decimal("0.90")) == "ok"
    assert status_for(Decimal("0.899")) == "needs_review"


# ------------------------------------------------------------------ RAG


def test_chunker_keeps_sections_tables_and_size() -> None:
    long_paragraph = " ".join(f"word{i}" for i in range(1200))
    text = (
        "# Domestic tariff\nThe domestic tariff has blocks.\n\n"
        "Block | Energy charge | Fixed charge\n0-30 | 5.00 | 80.00\n31-60 | 9.00 | 210.00\n\n"
        f"## Long section\n{long_paragraph}"
    )
    chunks = chunk_pages([(1, text)])
    assert chunks[0].section == "Domestic tariff"
    assert "0-30: Energy charge = 5.00; Fixed charge = 80.00" in chunks[0].content
    assert all(c.token_count <= 760 for c in chunks)
    assert any(c.section == "Long section" for c in chunks)
    assert approx_tokens("a b c") == 4


def test_table_to_lines_ignores_separator_rows() -> None:
    lines = table_to_lines(["| A | B |", "|---|---|", "| x | 1 |"])
    assert lines == ["x: B = 1"]


def test_rrf_rewards_agreement() -> None:
    scores = rrf([[1, 2, 3], [3, 1, 4]])
    assert max(scores, key=lambda k: scores[k]) == 1
    assert scores[3] > scores[2]


# ------------------------------------------------------------------ guards


def test_figures_are_found_and_normalised() -> None:
    text = "Your bill is Rs. 4,512.37 for 145 kWh, up 38% (LKR 300)."
    assert figures_in(text) == ["4512.37", "300", "145", "38"]


def test_numeric_guard_allows_only_traceable_numbers() -> None:
    allowed = collect_numbers({"total": "4512.37", "units_kwh": "145.00", "pct": "38.0"})
    assert unverified_figures("Rs 4,512.37 for 145 units, 38% more", allowed) == []
    assert unverified_figures("about Rs 4,600", allowed) == ["4600"]
    text, removed = drop_unverified_sentences(
        "Total is Rs 4,512.37. It will be Rs 9,999 next month. Save power.", allowed
    )
    assert removed == 1
    assert "9,999" not in text and "4,512.37" in text and text.endswith(UNVERIFIED_NOTE)


def test_citation_guard() -> None:
    answer = (
        "PUCSL approved a new tariff [c1]. The Electricity Act says otherwise. "
        "Fake source [c9]. Use fans instead of AC."
    )
    report = apply_citation_guard(answer, {"c1"})
    assert report.cited_ids == ["c1"]
    assert report.citations_removed == 1
    assert "Electricity Act" not in report.text
    assert "[c9]" not in report.text and "Use fans" in report.text
