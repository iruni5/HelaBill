"""Authentication, profile, account deletion and user isolation (§3, §9, M3 criteria)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import httpx
import jwt
import pytest
from sqlalchemy import select, text

from .conftest import register


async def test_register_login_and_me(client: httpx.AsyncClient) -> None:
    headers = await register(client, "new@example.com")
    me = (await client.get("/api/v1/me", headers=headers)).json()
    assert me["email"] == "new@example.com"
    assert me["display_name"] == "Tester"
    assert me["preferred_language"] == "en"
    login = await client.post(
        "/api/v1/dev-auth/login",
        json={"email": "NEW@example.com", "password": "a-long-password-1"},
    )
    assert login.status_code == 200


async def test_duplicate_email_and_wrong_password(client: httpx.AsyncClient) -> None:
    await register(client, "dup@example.com")
    again = await client.post(
        "/api/v1/dev-auth/register", json={"email": "dup@example.com", "password": "x" * 12}
    )
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "EMAIL_TAKEN"
    wrong = await client.post(
        "/api/v1/dev-auth/login", json={"email": "dup@example.com", "password": "nope-nope-nope"}
    )
    assert wrong.status_code == 401
    assert wrong.json()["error"]["code"] == "INVALID_CREDENTIALS"


async def test_short_password_rejected(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/api/v1/dev-auth/register", json={"email": "s@example.com", "password": "short"}
    )
    assert response.status_code == 422
    body = response.json()["error"]
    assert body["code"] == "VALIDATION_ERROR" and body["request_id"]


@pytest.mark.parametrize("header", [None, "Bearer not-a-jwt", "Basic abc"])
async def test_protected_routes_need_a_valid_token(
    client: httpx.AsyncClient, header: str | None
) -> None:
    headers = {"Authorization": header} if header else {}
    response = await client.get("/api/v1/me", headers=headers)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


async def test_expired_and_foreign_tokens_rejected(
    client: httpx.AsyncClient, settings: object
) -> None:
    from app.core.config import get_settings

    s = get_settings()
    now = datetime.now(UTC)
    base = {
        "sub": "00000000-0000-0000-0000-000000000001",
        "aud": "authenticated",
        "iss": "helabill-local",
    }
    expired = jwt.encode(
        {**base, "iat": now - timedelta(hours=2), "exp": now - timedelta(hours=1)},
        s.local_jwt_secret.get_secret_value(),
        algorithm="HS256",
    )
    forged = jwt.encode({**base, "exp": now + timedelta(hours=1)}, "x" * 40, algorithm="HS256")
    for token in (expired, forged):
        response = await client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401


async def test_patch_profile(client: httpx.AsyncClient, user_a: dict[str, str]) -> None:
    response = await client.patch(
        "/api/v1/me", headers=user_a, json={"display_name": "Nimal", "preferred_language": "si"}
    )
    assert response.status_code == 200
    assert response.json()["preferred_language"] == "si"
    bad = await client.patch("/api/v1/me", headers=user_a, json={"preferred_language": "fr"})
    assert bad.status_code == 422


async def test_premises_hash_account_number(
    client: httpx.AsyncClient, user_a: dict[str, str]
) -> None:
    created = await client.post(
        "/api/v1/premises",
        headers=user_a,
        json={"nickname": "Kandy house", "account_ref": "12-3456-7890"},
    )
    assert created.status_code == 201
    assert created.json()["account_ref_last4"] == "7890"
    from app.db.models import Premises
    from app.db.session import sessionmaker

    async with sessionmaker()() as session:
        row = (await session.scalars(select(Premises))).one()
        assert row.account_ref_hash and "1234567890" not in row.account_ref_hash
    dup = await client.post(
        "/api/v1/premises", headers=user_a, json={"nickname": "Again", "account_ref": "1234567890"}
    )
    assert dup.status_code == 409


async def _seed_resources(client: httpx.AsyncClient, headers: dict[str, str]) -> dict[str, str]:
    bill = await client.post(
        "/api/v1/bills",
        headers=headers,
        json={"period_start": "2026-06-01", "period_end": "2026-07-01", "units_kwh": "105"},
    )
    assert bill.status_code == 201, bill.text
    conv = await client.post(
        "/api/v1/assistant/conversations", headers=headers, json={"language": "en"}
    )
    from synth import make_bill

    upload = await client.post(
        "/api/v1/documents",
        headers=headers,
        files={"file": ("bill.pdf", make_bill(1).pdf, "application/pdf")},
    )
    assert upload.status_code == 202, upload.text
    premises = (await client.get("/api/v1/premises", headers=headers)).json()["items"][0]
    return {
        "bill": bill.json()["bill"]["id"],
        "conversation": conv.json()["id"],
        "document": upload.json()["document_id"],
        "premises": premises["id"],
    }


async def test_user_b_gets_404_for_every_resource_of_user_a(
    client: httpx.AsyncClient, user_a: dict[str, str], user_b: dict[str, str]
) -> None:
    ids = await _seed_resources(client, user_a)
    probes = [
        ("GET", f"/api/v1/bills/{ids['bill']}", None),
        ("PATCH", f"/api/v1/bills/{ids['bill']}", {"units_kwh": "10"}),
        ("DELETE", f"/api/v1/bills/{ids['bill']}", None),
        ("GET", f"/api/v1/documents/{ids['document']}", None),
        ("GET", f"/api/v1/documents/{ids['document']}/file-url", None),
        ("GET", f"/api/v1/documents/{ids['document']}/extraction", None),
        (
            "PATCH",
            f"/api/v1/documents/{ids['document']}/extraction",
            {"fields": {"units_kwh": "1"}},
        ),
        ("POST", f"/api/v1/documents/{ids['document']}/confirm", {}),
        ("DELETE", f"/api/v1/documents/{ids['document']}", None),
        ("GET", f"/api/v1/assistant/conversations/{ids['conversation']}", None),
        ("DELETE", f"/api/v1/assistant/conversations/{ids['conversation']}", None),
        (
            "POST",
            f"/api/v1/assistant/conversations/{ids['conversation']}/messages",
            {"content": "hi"},
        ),
        (
            "POST",
            "/api/v1/bills",
            {
                "premises_id": ids["premises"],
                "period_start": "2026-08-01",
                "period_end": "2026-09-01",
                "units_kwh": "5",
            },
        ),
        (
            "GET",
            f"/api/v1/bills/compare?a={ids['bill']}&b=00000000-0000-0000-0000-000000000001",
            None,
        ),
    ]
    for method, url, body in probes:
        response = await client.request(method, url, headers=user_b, json=body)
        assert response.status_code == 404, (method, url, response.status_code)
    # Lists for user B are empty.
    for url in (
        "/api/v1/bills",
        "/api/v1/documents",
        "/api/v1/assistant/conversations",
        "/api/v1/premises",
    ):
        assert (await client.get(url, headers=user_b)).json()["items"] == []
    summary = (await client.get("/api/v1/analytics/summary", headers=user_b)).json()
    assert summary["bill_count"] == 0
    # A's data is untouched.
    assert (await client.get(f"/api/v1/bills/{ids['bill']}", headers=user_a)).status_code == 200


async def test_delete_account_removes_everything(
    client: httpx.AsyncClient, user_a: dict[str, str], tmp_storage: object
) -> None:
    ids = await _seed_resources(client, user_a)
    bad = await client.request("DELETE", "/api/v1/me", headers=user_a, json={"confirm": "yes"})
    assert bad.status_code == 422
    response = await client.request(
        "DELETE", "/api/v1/me", headers=user_a, json={"confirm": "DELETE"}
    )
    assert response.status_code == 202
    from app.db.session import sessionmaker

    async with sessionmaker()() as session:
        for table in (
            "bills",
            "documents",
            "calculations",
            "conversations",
            "premises",
            "profiles",
        ):
            count = await session.scalar(text(f"select count(*) from {table}"))
            assert count == 0, table
        assert await session.scalar(text("select count(*) from auth.users")) == 0
    from pathlib import Path

    assert not any(Path(str(tmp_storage)).rglob(f"{ids['document']}.*"))
