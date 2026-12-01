"""Document processing pipeline orchestration (§5 stages 3–10).

``run_pipeline`` is pure CPU work (no DB) so the job runner executes it in a
worker thread. ``save_run`` / ``extraction_view`` handle persistence and the
review API shape.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pymupdf
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.models import ExtractedField, ExtractionRun
from app.documents.pages import Word, pdf_pages, render_page_png
from app.extraction.extractor import FIELD_NAMES, FieldValue, extract_fields
from app.extraction.validation import failed_fields, run_checks, score, status_for
from app.ocr.tesseract import OcrEngine, OcrUnavailable, TesseractEngine

REQUIRED_FOR_BILL = ("period_start", "period_end", "units_kwh")
EXTRACTOR_VERSION = "1.0.0"


@dataclass
class PipelineOutcome:
    route: str
    layout_id: str
    fields: dict[str, FieldValue]
    page_metrics: list[dict[str, Any]] = field(default_factory=list)
    engine_versions: dict[str, str] = field(default_factory=dict)


def _missing_required(fields: dict[str, FieldValue]) -> list[str]:
    have = set(fields)
    missing = [name for name in REQUIRED_FOR_BILL if name not in have]
    if "units_kwh" in missing and {"prev_reading", "curr_reading"} <= have:
        missing.remove("units_kwh")
    return missing


def run_pipeline(
    data: bytes,
    mime_type: str,
    settings: Settings,
    *,
    ocr_factory: Callable[[], OcrEngine] | None = None,
) -> PipelineOutcome:
    """Route each page (text layer vs OCR), extract fields, report metrics."""
    factory = ocr_factory or (lambda: TesseractEngine(settings))
    versions = {"extractor": EXTRACTOR_VERSION, "pymupdf": pymupdf.VersionBind}
    metrics: list[dict[str, Any]] = []
    text_words: list[Word] = []
    ocr_images: list[tuple[int, bytes]] = []

    if mime_type == "application/pdf":
        for page in pdf_pages(data):
            metrics.append(
                {
                    "page": page.page,
                    "text_layer_usable": page.usable,
                    "reasons": page.reasons,
                    "words": len(page.words),
                }
            )
            if page.usable:
                text_words.extend(page.words)
            else:
                ocr_images.append((page.page, render_page_png(data, page.page)))
    else:
        ocr_images.append((1, data))
        metrics.append({"page": 1, "text_layer_usable": False, "reasons": ["image"]})

    pepper = settings.pepper
    if text_words and not ocr_images:
        result = extract_fields(text_words, pepper=pepper)
        missing = _missing_required(result.fields)
        if not missing:
            return PipelineOutcome("text", result.layout_id, result.fields, metrics, versions)
        # Hybrid: a usable text layer lacks required fields → OCR the page(s) to fill gaps.
        try:
            engine = factory()
        except OcrUnavailable:
            return PipelineOutcome("text", result.layout_id, result.fields, metrics, versions)
        versions["ocr"] = engine.version()
        ocr_words: list[Word] = []
        for page_no in sorted({w.page for w in text_words}):
            ocr_words.extend(engine.recognise(render_page_png(data, page_no), page_no))
        ocr_result = extract_fields(ocr_words, pepper=pepper, layout_id=result.layout_id)
        merged = dict(result.fields)
        for name in FIELD_NAMES:
            if name not in merged and name in ocr_result.fields:
                merged[name] = ocr_result.fields[name]
        return PipelineOutcome("hybrid", result.layout_id, merged, metrics, versions)

    engine = factory()  # raises OcrUnavailable when Tesseract is missing
    versions["ocr"] = engine.version()
    words = list(text_words)
    for page_no, image in ocr_images:
        page_words = engine.recognise(image, page_no)
        metrics_for = next(m for m in metrics if m["page"] == page_no)
        confs = [w.conf for w in page_words if w.conf is not None]
        metrics_for["ocr_words"] = len(page_words)
        metrics_for["ocr_mean_conf"] = round(sum(confs) / len(confs), 1) if confs else None
        words.extend(page_words)
    result = extract_fields(words, pepper=pepper)
    route = "hybrid" if text_words else "ocr"
    return PipelineOutcome(route, result.layout_id, result.fields, metrics, versions)


def score_fields(fields: dict[str, FieldValue]) -> tuple[list[dict[str, Any]], list[Any]]:
    """Apply checks + the confidence formula. Returns (field rows, checks)."""
    values = {name: fv.value for name, fv in fields.items()}
    checks = run_checks(values)
    failed = failed_fields(checks)
    rows: list[dict[str, Any]] = []
    for name in FIELD_NAMES:
        fv = fields.get(name)
        if fv is None or fv.value is None:
            rows.append(
                {
                    "field_name": name,
                    "status": "missing",
                    "value": None,
                    "raw_text": None,
                    "confidence": None,
                    "page": None,
                    "bbox": None,
                    "base": None,
                }
            )
            continue
        base = min(fv.source_conf, fv.pattern_score)
        confidence = score(fv.source_conf, fv.pattern_score, name in failed)
        rows.append(
            {
                "field_name": name,
                "status": status_for(confidence),
                "value": fv.value,
                "raw_text": f"hmac-sha256:{fv.secret}" if fv.secret else fv.raw_text,
                "confidence": confidence,
                "page": fv.page,
                "bbox": fv.bbox,
                "base": str(base),
            }
        )
    return rows, checks


async def save_run(
    session: AsyncSession, document_id: uuid.UUID, outcome: PipelineOutcome
) -> ExtractionRun:
    rows, _ = score_fields(outcome.fields)
    base_conf = {r["field_name"]: r["base"] for r in rows if r["base"] is not None}
    run = ExtractionRun(
        document_id=document_id,
        route=outcome.route,
        layout_id=outcome.layout_id,
        engine_versions=outcome.engine_versions,
        # The last entry keeps each field's pre-check confidence so checks can be
        # re-run after user corrections (docs/adr/0003-schema-extensions.md).
        page_metrics=[*outcome.page_metrics, {"kind": "field_base_conf", "values": base_conf}],
        finished_at=datetime.now(UTC),
    )
    session.add(run)
    await session.flush()
    for row in rows:
        session.add(
            ExtractedField(
                run_id=run.id,
                field_name=row["field_name"],
                raw_text=row["raw_text"],
                value=row["value"],
                confidence=row["confidence"],
                page=row["page"],
                bbox=row["bbox"],
                status=row["status"],
            )
        )
    await session.flush()
    return run


def current_value(f: ExtractedField) -> str | None:
    return f.user_value if f.status == "corrected" else f.value


def extraction_view(
    document_id: uuid.UUID, run: ExtractionRun, fields: list[ExtractedField]
) -> dict[str, Any]:
    """Review payload: re-runs checks on current values and re-scores untouched fields."""
    base_conf: dict[str, str] = {}
    for item in run.page_metrics or []:
        if isinstance(item, dict) and item.get("kind") == "field_base_conf":
            base_conf = item.get("values", {})
    by_name = {f.field_name: f for f in fields}
    values = {name: current_value(f) for name, f in by_name.items()}
    checks = run_checks(values)
    failed = failed_fields(checks)
    out_fields: list[dict[str, Any]] = []
    unresolved: list[str] = []
    for name in FIELD_NAMES:
        f = by_name.get(name)
        if f is None:
            continue
        status, confidence = f.status, f.confidence
        if status in ("ok", "needs_review") and name in base_conf:
            base = Decimal(base_conf[name])
            confidence = score(base, base, name in failed)
            status = status_for(confidence)
        if status == "needs_review":
            unresolved.append(name)
        out_fields.append(
            {
                "name": name,
                "value": f.value,
                "raw_text": None if name == "account_number" else f.raw_text,
                "confidence": str(confidence) if confidence is not None else None,
                "status": status,
                "page": f.page,
                "bbox": f.bbox,
                "user_value": f.user_value,
            }
        )
    have = {name for name, v in values.items() if v}
    missing_required = [n for n in REQUIRED_FOR_BILL if n not in have]
    if "units_kwh" in missing_required and {"prev_reading", "curr_reading"} <= have:
        missing_required.remove("units_kwh")
    # Flagged fields first (§5 stage 11).
    order = {"needs_review": 0, "missing": 1, "corrected": 2, "ok": 3}
    out_fields.sort(key=lambda item: order.get(item["status"], 9))
    return {
        "document_id": str(document_id),
        "run_id": str(run.id),
        "route": run.route,
        "layout_id": run.layout_id,
        "fields": out_fields,
        "checks": [c.to_dict() for c in checks],
        "can_confirm": not unresolved and not missing_required,
        "unresolved": unresolved + missing_required,
    }
