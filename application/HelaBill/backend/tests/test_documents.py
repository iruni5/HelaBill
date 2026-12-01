"""Upload gate, background extraction job, review and confirm (M5/M6 criteria)."""

from __future__ import annotations

import io
from typing import Any

import httpx
import pymupdf
import pytest
from PIL import Image
from sqlalchemy import select
from synth import make_bill, photo_from_pdf


async def _run_jobs() -> int:
    from app.core.config import get_settings
    from app.jobs.runner import run_until_empty

    return await run_until_empty(get_settings())


async def _upload(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    data: bytes,
    name: str = "bill.pdf",
    mime: str = "application/pdf",
) -> httpx.Response:
    return await client.post(
        "/api/v1/documents", headers=headers, files={"file": (name, data, mime)}
    )


async def test_pdf_upload_extract_review_confirm(
    client: httpx.AsyncClient, user_a: dict[str, str]
) -> None:
    bill = make_bill(11)
    truth = bill.truth
    upload = await _upload(client, user_a, bill.pdf)
    assert upload.status_code == 202, upload.text
    doc_id = upload.json()["document_id"]
    status = (await client.get(f"/api/v1/documents/{doc_id}", headers=user_a)).json()
    assert status["status"] == "queued" and status["stage"] == "queued"
    not_ready = await client.get(f"/api/v1/documents/{doc_id}/extraction", headers=user_a)
    assert not_ready.status_code == 409

    assert await _run_jobs() == 1
    status = (await client.get(f"/api/v1/documents/{doc_id}", headers=user_a)).json()
    assert (status["status"], status["stage"], status["progress_pct"]) == (
        "needs_review",
        "done",
        100,
    )

    extraction = (await client.get(f"/api/v1/documents/{doc_id}/extraction", headers=user_a)).json()
    assert extraction["route"] == "text"
    assert extraction["layout_id"] == "ceb_ebill_v1"
    fields = {f["name"]: f for f in extraction["fields"]}
    for name in (
        "period_start",
        "period_end",
        "prev_reading",
        "curr_reading",
        "units_kwh",
        "fixed_charge",
        "energy_charge",
        "total_payable",
        "due_date",
    ):
        assert fields[name]["value"] == truth[name], name
        assert fields[name]["status"] == "ok"
        assert fields[name]["bbox"] is not None
    assert fields["account_number"]["value"] == "****" + truth["account_number"][-4:]
    assert fields["account_number"]["raw_text"] is None  # never exposed
    assert all(c["passed"] for c in extraction["checks"]), extraction["checks"]
    assert extraction["can_confirm"] is True

    confirm = await client.post(f"/api/v1/documents/{doc_id}/confirm", headers=user_a, json={})
    assert confirm.status_code == 201, confirm.text
    calc = confirm.json()["calculation"]
    assert calc["total"] == truth["engine_total"]
    bill_detail = (
        await client.get(f"/api/v1/bills/{confirm.json()['bill_id']}", headers=user_a)
    ).json()
    assert bill_detail["bill"]["source"] == "upload"
    assert bill_detail["bill"]["printed_total"] == truth["total_payable"]
    assert bill_detail["document"]["id"] == doc_id
    # The difference is exactly the synthetic SSCL + arrears HelaBill does not price yet.
    from decimal import Decimal

    expected = Decimal(truth["total_payable"]) - Decimal(truth["engine_total"])
    assert Decimal(bill_detail["summary"]["difference"]) == expected

    again = await client.post(f"/api/v1/documents/{doc_id}/confirm", headers=user_a, json={})
    assert again.status_code == 409
    listing = (await client.get("/api/v1/documents", headers=user_a)).json()["items"]
    assert listing[0]["bill_id"] == confirm.json()["bill_id"]

    # Premises learnt the account (hash + last 4) from the bill.
    premises = (await client.get("/api/v1/premises", headers=user_a)).json()["items"]
    assert premises[0]["account_ref_last4"] is None  # last4 only set via POST /premises
    from app.db.models import Premises
    from app.db.session import sessionmaker

    async with sessionmaker()() as session:
        row = (await session.scalars(select(Premises))).one()
        assert row.account_ref_hash and truth["account_number"] not in row.account_ref_hash


async def test_review_corrections_drive_checks_and_confirm(
    client: httpx.AsyncClient, user_a: dict[str, str]
) -> None:
    upload = await _upload(client, user_a, make_bill(12).pdf)
    doc_id = upload.json()["document_id"]
    await _run_jobs()
    url = f"/api/v1/documents/{doc_id}/extraction"
    # A wrong correction makes the readings check fail and flags the untouched reading.
    response = await client.patch(url, headers=user_a, json={"fields": {"units_kwh": "1"}})
    body = response.json()
    check = next(c for c in body["checks"] if c["rule"] == "readings_match_units")
    assert check["passed"] is False
    statuses = {f["name"]: f["status"] for f in body["fields"]}
    assert statuses["units_kwh"] == "corrected"
    assert statuses["prev_reading"] == "needs_review"
    assert body["can_confirm"] is False
    blocked = await client.post(f"/api/v1/documents/{doc_id}/confirm", headers=user_a, json={})
    assert blocked.status_code == 422
    assert blocked.json()["error"]["code"] == "UNRESOLVED_FIELDS"
    # Invalid corrections are rejected per field.
    bad = await client.patch(url, headers=user_a, json={"fields": {"period_end": "next week"}})
    assert bad.status_code == 422 and bad.json()["error"]["details"]["field"] == "period_end"
    unknown = await client.patch(url, headers=user_a, json={"fields": {"name": "x"}})
    assert unknown.status_code == 422
    # Clearing the bad value restores the original checks.
    restored = await client.patch(url, headers=user_a, json={"fields": {"units_kwh": None}})
    assert restored.json()["can_confirm"] is True  # units come from the readings


async def test_duplicate_upload_points_to_original(
    client: httpx.AsyncClient, user_a: dict[str, str], user_b: dict[str, str]
) -> None:
    pdf = make_bill(13).pdf
    first = await _upload(client, user_a, pdf)
    second = await _upload(client, user_a, pdf, name="renamed.pdf")
    assert second.status_code == 409
    error = second.json()["error"]
    assert error["code"] == "DUPLICATE_UPLOAD"
    assert error["details"]["existing_document_id"] == first.json()["document_id"]
    # Another user may upload the same file.
    assert (await _upload(client, user_b, pdf)).status_code == 202


async def test_upload_gate_rejections(client: httpx.AsyncClient, user_a: dict[str, str]) -> None:
    disguised = await _upload(client, user_a, b"MZ\x90\x00 not really a pdf" * 10, name="bill.pdf")
    assert disguised.status_code == 415
    assert disguised.json()["error"]["code"] == "UNSUPPORTED_TYPE"
    too_big = await _upload(client, user_a, b"%PDF-1.7\n" + b"0" * (11 * 1024 * 1024))
    assert too_big.status_code == 413
    doc = pymupdf.open()
    for _ in range(6):
        doc.new_page()
    six_pages = await _upload(client, user_a, doc.tobytes())
    assert six_pages.status_code == 422
    assert six_pages.json()["error"]["code"] == "TOO_MANY_PAGES"
    corrupt = await _upload(client, user_a, b"%PDF-1.7 garbage that is not a pdf")
    assert corrupt.status_code == 422
    empty = await _upload(client, user_a, b"")
    assert empty.status_code == 422


async def test_image_is_reencoded_without_exif(
    client: httpx.AsyncClient, user_a: dict[str, str], tmp_storage: Any
) -> None:
    image = Image.new("RGB", (400, 300), "white")
    exif = Image.Exif()
    exif[0x8825] = {2: (6, 55, 0)}  # GPSInfo
    exif[0x010F] = "PhoneMaker"
    buf = io.BytesIO()
    image.save(buf, format="JPEG", exif=exif)
    upload = await _upload(client, user_a, buf.getvalue(), name="photo.jpg", mime="image/jpeg")
    assert upload.status_code == 202
    from pathlib import Path

    stored = next(Path(tmp_storage).rglob(f"{upload.json()['document_id']}.jpg"))
    with Image.open(stored) as saved:
        assert not saved.getexif()


async def test_image_without_tesseract_fails_cleanly(
    client: httpx.AsyncClient, user_a: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.ocr import tesseract

    monkeypatch.setattr(tesseract, "_probe", lambda cmd: None)
    rng = __import__("random").Random(1)
    photo = photo_from_pdf(make_bill(14).pdf, rng, degraded=False)
    upload = await _upload(client, user_a, photo, name="photo.jpg", mime="image/jpeg")
    doc_id = upload.json()["document_id"]
    await _run_jobs()
    status = (await client.get(f"/api/v1/documents/{doc_id}", headers=user_a)).json()
    assert status["status"] == "failed"
    assert status["error_code"] == "OCR_UNAVAILABLE"
    extraction = await client.get(f"/api/v1/documents/{doc_id}/extraction", headers=user_a)
    assert extraction.status_code == 409
    assert extraction.json()["error"]["details"]["error_code"] == "OCR_UNAVAILABLE"


async def test_image_route_with_fake_ocr_engine(
    client: httpx.AsyncClient, user_a: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """OCR route end-to-end with a deterministic engine: low word confidence → needs_review."""
    from app.documents.pages import pdf_pages
    from app.services import extraction

    bill = make_bill(15)
    words = [w for p in pdf_pages(bill.pdf) for w in p.words]

    class FakeOcr:
        name = "fake"

        def version(self) -> str:
            return "fake-ocr 1.0"

        def recognise(self, image: bytes, page: int) -> list[Any]:
            from dataclasses import replace

            # Units word recognised with low confidence; everything else confident.
            return [
                replace(w, conf=55.0 if w.text == bill.truth["units_kwh"] else 96.0) for w in words
            ]

    original = extraction.run_pipeline
    monkeypatch.setattr(
        "app.jobs.runner.run_pipeline",
        lambda data, mime, settings: original(data, mime, settings, ocr_factory=FakeOcr),
    )
    rng = __import__("random").Random(2)
    photo = photo_from_pdf(bill.pdf, rng, degraded=True)
    upload = await _upload(client, user_a, photo, name="photo.jpg", mime="image/jpeg")
    await _run_jobs()
    body = (
        await client.get(
            f"/api/v1/documents/{upload.json()['document_id']}/extraction", headers=user_a
        )
    ).json()
    assert body["route"] == "ocr"
    fields = {f["name"]: f for f in body["fields"]}
    assert fields["units_kwh"]["status"] == "needs_review"
    assert fields["units_kwh"]["confidence"] == "0.550"
    assert fields["period_end"]["status"] == "ok" and fields["period_end"]["confidence"] == "0.960"
    assert body["fields"][0]["status"] == "needs_review"  # flagged fields first
    assert "units_kwh" in body["unresolved"]


async def test_storage_failure_is_retried_then_fails(
    client: httpx.AsyncClient, user_a: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from sqlalchemy import update

    from app.db.models import Job
    from app.db.session import sessionmaker
    from app.integrations import storage as storage_module

    upload = await _upload(client, user_a, make_bill(16).pdf)
    store = storage_module.get_storage(__import__("app.core.config", fromlist=["x"]).get_settings())

    async def broken_get(path: str) -> bytes:
        raise storage_module.StorageError("down")

    monkeypatch.setattr(store, "get", broken_get)
    for _ in range(5):
        await _run_jobs()
        async with sessionmaker()() as session:  # make the back-off due immediately
            await session.execute(update(Job).values(run_after=__import__("sqlalchemy").func.now()))
            await session.commit()
    async with sessionmaker()() as session:
        job = (await session.scalars(select(Job))).one()
        assert (job.status, job.attempts, job.last_error) == ("failed", 5, "STORAGE_UNAVAILABLE")
    status = (
        await client.get(f"/api/v1/documents/{upload.json()['document_id']}", headers=user_a)
    ).json()
    assert status["status"] == "failed"


async def test_file_url_and_delete(client: httpx.AsyncClient, user_a: dict[str, str]) -> None:
    pdf = make_bill(17).pdf
    upload = await _upload(client, user_a, pdf)
    doc_id = upload.json()["document_id"]
    link = (await client.get(f"/api/v1/documents/{doc_id}/file-url", headers=user_a)).json()
    assert link["url"].startswith("/api/v1/files/")
    served = await client.get(link["url"])
    assert served.status_code == 200 and served.content == pdf
    assert served.headers["content-type"] == "application/pdf"
    tampered = await client.get(link["url"][:-3] + "abc")
    assert tampered.status_code == 404
    await _run_jobs()
    confirm = await client.post(f"/api/v1/documents/{doc_id}/confirm", headers=user_a, json={})
    bill_id = confirm.json()["bill_id"]
    assert (await client.delete(f"/api/v1/documents/{doc_id}", headers=user_a)).status_code == 204
    # The bill stays (document link cleared) unless with_bill=true.
    detail = (await client.get(f"/api/v1/bills/{bill_id}", headers=user_a)).json()
    assert detail["document"] is None
    assert (await client.get(link["url"])).status_code == 410


async def test_purge_job_deletes_expired_files(
    client: httpx.AsyncClient, user_a: dict[str, str]
) -> None:
    from sqlalchemy import func, update

    from app.db.models import Document
    from app.db.session import sessionmaker
    from app.jobs.runner import enqueue

    upload = await _upload(client, user_a, make_bill(18).pdf)
    async with sessionmaker()() as session:
        await session.execute(
            update(Document).values(
                delete_after=func.now() - __import__("datetime").timedelta(days=1)
            )
        )
        await enqueue(session, "purge_expired")
        await session.commit()
    await _run_jobs()
    response = await client.get(f"/api/v1/documents/{upload.json()['document_id']}", headers=user_a)
    assert response.status_code == 404
