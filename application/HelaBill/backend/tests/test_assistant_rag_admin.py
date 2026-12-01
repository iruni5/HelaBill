"""Assistant (fake LLM), knowledge retrieval, admin routes and security (M8/M9/§9)."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy import text

from app.assistant.llm import (
    ChatMessage,
    LLMTurn,
    LLMUnavailable,
    ToolCall,
    ToolSpec,
    set_llm_override,
)

from .conftest import ROOT, register

EXPLAINERS = ROOT / "data" / "kb" / "explainers"


class FakeLLM:
    """Scripted LLM: each call pops the next turn. Records what it was sent."""

    model = "fake-llm"

    def __init__(self, turns: list[LLMTurn | Exception]) -> None:
        self.turns = turns
        self.calls: list[tuple[str, list[ChatMessage], list[ToolSpec] | None]] = []

    async def generate(
        self, system: str, messages: list[ChatMessage], tools: list[ToolSpec] | None
    ) -> LLMTurn:
        self.calls.append((system, list(messages), tools))
        turn = self.turns.pop(0)
        if isinstance(turn, Exception):
            raise turn
        return turn


def text_turn(content: str) -> LLMTurn:
    return LLMTurn(text=content, tool_calls=[], model="fake-llm", tokens_in=10, tokens_out=5)


def tool_turn(name: str, **args: Any) -> LLMTurn:
    return LLMTurn(text="", tool_calls=[ToolCall(name, args)], model="fake-llm")


@pytest.fixture
def fake_llm() -> AsyncIterator[Any]:
    holder: dict[str, FakeLLM] = {}

    def install(turns: list[LLMTurn | Exception]) -> FakeLLM:
        holder["llm"] = FakeLLM(turns)
        set_llm_override(holder["llm"])
        return holder["llm"]

    yield install
    set_llm_override(None)


def parse_sse(body: str) -> list[tuple[str, Any]]:
    events = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines() if ": " in line)
        events.append((lines["event"], json.loads(lines["data"])))
    return events


async def _ask(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    content: str,
    context: dict[str, str] | None = None,
) -> httpx.Response:
    conv = (
        await client.post(
            "/api/v1/assistant/conversations", headers=headers, json={"language": "en"}
        )
    ).json()
    return await client.post(
        f"/api/v1/assistant/conversations/{conv['id']}/messages",
        headers=headers,
        json={"content": content, "context": context},
    )


async def test_answer_uses_tool_numbers_and_persists(
    client: httpx.AsyncClient, user_a: dict[str, str], fake_llm: Any
) -> None:
    llm = fake_llm(
        [
            tool_turn(
                "calculate", units_kwh="145", period_start="2026-06-01", period_end="2026-07-01"
            ),
            text_turn("For 145 kWh the bill is Rs 4,880.00. This is an estimate."),
        ]
    )
    response = await _ask(client, user_a, "How much for 145 units in June?")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(response.text)
    assert events[0] == ("tool", {"name": "calculate"})
    done = events[-1][1]
    assert events[-1][0] == "done"
    assert done["content"] == "For 145 kWh the bill is Rs 4,880.00. This is an estimate."
    assert "".join(e[1]["text"] for e in events if e[0] == "token") == done["content"]
    assert done["guard"] == {"numeric_removed": 0, "citations_removed": 0}
    assert done["usage"]["requests_today"] == 1
    # The tool result handed to the LLM came from the engine.
    tool_message = next(m for m in llm.calls[1][1] if m.role == "tool")
    assert tool_message.tool_result["total"] == "4880.00"
    conv_id = (await client.get("/api/v1/assistant/conversations", headers=user_a)).json()["items"][
        0
    ]
    history = (
        await client.get(f"/api/v1/assistant/conversations/{conv_id['id']}", headers=user_a)
    ).json()
    assert [m["role"] for m in history["messages"]] == ["user", "assistant"]
    assert history["title"] == "How much for 145 units in June?"


async def test_numeric_guard_regenerates_then_drops_untraceable_figures(
    client: httpx.AsyncClient, user_a: dict[str, str], fake_llm: Any
) -> None:
    llm = fake_llm(
        [
            text_turn("Your bill will be about Rs 5,000. Use fans."),
            text_turn("It should be roughly Rs 5,100 next month. Use fans."),
        ]
    )
    events = parse_sse((await _ask(client, user_a, "Estimate my next bill")).text)
    done = events[-1][1]
    assert "5,100" not in done["content"] and "5,000" not in done["content"]
    assert "Use fans." in done["content"]
    assert done["content"].endswith("I couldn't verify that figure.")
    assert done["guard"]["numeric_removed"] == 1
    assert "Correction" in llm.calls[1][1][-1].content  # regenerated once with a note


async def test_bill_context_is_minimised(
    client: httpx.AsyncClient, user_a: dict[str, str], fake_llm: Any
) -> None:
    bill = (
        await client.post(
            "/api/v1/bills",
            headers=user_a,
            json={
                "period_start": "2026-06-01",
                "period_end": "2026-07-01",
                "units_kwh": "105",
                "printed_total": "2930.00",
            },
        )
    ).json()["bill"]
    llm = fake_llm([text_turn("HelaBill calculated Rs 2,860.00; your bill shows Rs 2,930.00.")])
    events = parse_sse(
        (await _ask(client, user_a, "Why is it different?", {"bill_id": bill["id"]})).text
    )
    assert events[-1][1]["guard"]["numeric_removed"] == 0
    context = llm.calls[0][0].split("Bill context", 1)[1]
    assert "2860.00" in context
    for private in ("a@example.com", "account", "Tester", "premises", "user_id"):
        assert private not in context


async def test_citations_from_knowledge_and_uncited_official_claims(
    client: httpx.AsyncClient, user_a: dict[str, str], fake_llm: Any, admin: dict[str, str]
) -> None:
    await _ingest_explainer(client, admin)
    fake_llm(
        [
            tool_turn("search_knowledge", query="fixed charge highest block"),
            text_turn(
                "HelaBill applies the fixed charge of the highest block reached [c1]. "
                "PUCSL says the fixed charge never changes."
            ),
        ]
    )
    events = parse_sse((await _ask(client, user_a, "How is the fixed charge chosen?")).text)
    citations = [e[1] for e in events if e[0] == "citation"]
    assert len(citations) == 1 and citations[0]["publisher"] == "HelaBill"
    done = events[-1][1]
    assert "[c1]" in done["content"]
    assert "never changes" not in done["content"]  # uncited official claim removed
    assert done["guard"]["citations_removed"] == 1


async def test_quota_and_unavailable_paths(
    client: httpx.AsyncClient,
    user_a: dict[str, str],
    fake_llm: Any,
    settings: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_llm_override(None)
    unavailable = await _ask(client, user_a, "hello")
    assert unavailable.status_code == 503
    assert unavailable.json()["error"]["code"] == "AI_UNAVAILABLE"

    monkeypatch.setattr(settings, "ai_daily_limit_per_user", 1)
    fake_llm([text_turn("Hello."), text_turn("Again.")])
    assert (await _ask(client, user_a, "hi")).status_code == 200
    limited = await _ask(client, user_a, "hi again")
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "AI_DAILY_LIMIT"
    usage = (await client.get("/api/v1/assistant/usage", headers=user_a)).json()
    assert usage["requests_today"] == 1 and usage["daily_limit"] == 1


async def test_llm_failure_mid_stream_sends_error_event(
    client: httpx.AsyncClient, user_a: dict[str, str], fake_llm: Any
) -> None:
    fake_llm([LLMUnavailable("timeout")])
    events = parse_sse((await _ask(client, user_a, "hi")).text)
    assert events == [
        (
            "error",
            {"code": "AI_UNAVAILABLE", "message": "The assistant is temporarily unavailable."},
        )
    ]


async def test_tool_cannot_read_other_users_bills(
    client: httpx.AsyncClient, user_a: dict[str, str], user_b: dict[str, str], fake_llm: Any
) -> None:
    bill = (
        await client.post(
            "/api/v1/bills",
            headers=user_a,
            json={"period_start": "2026-06-01", "period_end": "2026-07-01", "units_kwh": "105"},
        )
    ).json()
    llm = fake_llm(
        [
            tool_turn("get_bill_summary", bill_id=bill["bill"]["id"]),
            text_turn("I could not find that bill."),
        ]
    )
    await _ask(client, user_b, "Show bill")
    tool_message = next(m for m in llm.calls[1][1] if m.role == "tool")
    assert tool_message.tool_result == {"error": "NOT_FOUND", "message": "Bill not found"}


# ------------------------------------------------------------------ knowledge + admin


@pytest.fixture
async def admin(client: httpx.AsyncClient) -> dict[str, str]:
    await register(client, "admin@example.com")
    from app.db.session import sessionmaker

    async with sessionmaker()() as session:
        await session.execute(
            text(
                'update auth.users set raw_app_meta_data = \'{"role": "admin"}\' '
                "where email = 'admin@example.com'"
            )
        )
        await session.commit()
    login = await client.post(
        "/api/v1/dev-auth/login",
        json={"email": "admin@example.com", "password": "a-long-password-1"},
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


async def _ingest_explainer(client: httpx.AsyncClient, admin: dict[str, str]) -> str:
    path = EXPLAINERS / "how-helabill-calculates.md"
    response = await client.post(
        "/api/v1/admin/knowledge/documents",
        headers=admin,
        data={
            "source_url": "about:helabill-explainer",
            "title": "How HelaBill calculates",
            "publisher": "HelaBill",
            "doc_type": "explainer",
            "language": "en",
        },
        files={"file": (path.name, path.read_bytes(), "text/markdown")},
    )
    assert response.status_code == 202, response.text
    from app.core.config import get_settings
    from app.jobs.runner import run_until_empty

    await run_until_empty(get_settings())
    return str(response.json()["document_id"])


async def test_knowledge_ingest_list_and_search(
    client: httpx.AsyncClient, admin: dict[str, str], user_a: dict[str, str]
) -> None:
    await _ingest_explainer(client, admin)
    docs = (await client.get("/api/v1/knowledge/documents")).json()["items"]
    assert docs[0]["status"] == "ingested" and docs[0]["publisher"] == "HelaBill"
    results = (await client.get("/api/v1/knowledge/search?q=levy SSCL")).json()
    assert results["mode"] == "keyword"  # no Gemini key in tests
    assert results["results"] and "levy" in results["results"][0]["snippet"].lower()
    assert results["results"][0]["section"] == "Taxes and levies"
    none = (await client.get("/api/v1/knowledge/search?q=zebra crossing rules")).json()
    assert none["results"] == []
    forbidden = await client.post(
        "/api/v1/admin/knowledge/documents",
        headers=user_a,
        data={"source_url": "x", "title": "x", "publisher": "x", "doc_type": "x"},
        files={"file": ("a.md", b"# x", "text/plain")},
    )
    assert forbidden.status_code == 403


async def test_admin_tariff_import_and_verify(
    client: httpx.AsyncClient, admin: dict[str, str], user_a: dict[str, str]
) -> None:
    fixture = (
        ROOT
        / "packages"
        / "tariff_engine"
        / "tests"
        / "fixtures"
        / "tariffs"
        / "TEST-DOMESTIC-A.yaml"
    ).read_text(encoding="utf-8")
    yaml_text = (
        fixture.replace("TEST-DOMESTIC-A", "ADMIN-TEST-2031")
        .replace("effective_from: 2025-01-01", "effective_from: 2031-01-01")
        .replace("effective_to: 2026-01-01", "effective_to: 2032-01-01")
        .replace("status: verified", "status: draft")
    )
    files = {"file": ("t.yaml", yaml_text.encode(), "application/x-yaml")}
    assert (
        await client.post("/api/v1/admin/tariffs/import", headers=user_a, files=files)
    ).status_code == 403
    imported = await client.post("/api/v1/admin/tariffs/import", headers=admin, files=files)
    assert imported.status_code == 201 and imported.json() == {"versions": ["ADMIN-TEST-2031"]}
    again = await client.post("/api/v1/admin/tariffs/import", headers=admin, files=files)
    assert again.status_code == 409
    bad = await client.post(
        "/api/v1/admin/tariffs/import",
        headers=admin,
        files={"file": ("t.yaml", b"id: X\nrate: '<TRANSCRIBE>'", "text/yaml")},
    )
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "RULES_INCOMPLETE"
    verified = await client.post(
        "/api/v1/admin/tariffs/ADMIN-TEST-2031/verify",
        headers=admin,
        json={"verified_by": "Test Admin"},
    )
    assert verified.status_code == 200 and verified.json()["status"] == "verified"
    calc = (
        await client.post(
            "/api/v1/calculator",
            json={"period_start": "2031-03-01", "period_end": "2031-03-31", "units_kwh": "31"},
        )
    ).json()
    assert calc["total"] == "369.00" and calc["is_estimate"] is False  # fixture: all verified
    # A second overlapping verified version is refused by the DB exclusion constraint.
    overlap = yaml_text.replace("ADMIN-TEST-2031", "ADMIN-TEST-2031B")
    await client.post(
        "/api/v1/admin/tariffs/import",
        headers=admin,
        files={"file": ("t.yaml", overlap.encode(), "text/yaml")},
    )
    conflict = await client.post(
        "/api/v1/admin/tariffs/ADMIN-TEST-2031B/verify",
        headers=admin,
        json={"verified_by": "Test Admin"},
    )
    assert conflict.status_code == 409 and conflict.json()["error"]["code"] == "OVERLAP"
    from app.db.session import sessionmaker

    async with sessionmaker()() as session:  # leave the shared tariff table as we found it
        await session.execute(text("delete from tariff_versions where id like 'ADMIN-TEST-%'"))
        await session.commit()
        from app.core.config import get_settings
        from app.services.tariffs import get_tariff_service

        await get_tariff_service(get_settings()).load_from_db(session)


# ------------------------------------------------------------------ security


async def test_security_headers_and_error_shape(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/health")
    for header in ("x-content-type-options", "referrer-policy", "x-frame-options", "x-request-id"):
        assert header in response.headers
    missing = await client.get("/api/v1/nope")
    assert missing.status_code == 404
    assert set(missing.json()["error"]) == {"code", "message", "details", "request_id"}


async def test_cors_allows_only_the_frontend_origin(client: httpx.AsyncClient) -> None:
    ok = await client.options(
        "/api/v1/health",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    evil = await client.options(
        "/api/v1/health",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in evil.headers


def test_production_refuses_unsafe_settings() -> None:
    from pydantic import ValidationError

    from app.core.config import Settings

    with pytest.raises(ValidationError, match="AUTH_MODE=local"):
        Settings(app_env="production", auth_mode="local", local_jwt_secret="x" * 40)
    with pytest.raises(ValidationError, match="TARIFF_ALLOW_DRAFT"):
        Settings(
            app_env="production",
            auth_mode="supabase",
            supabase_url="https://x.supabase.co",
            supabase_jwks_url="https://x/jwks",
            tariff_allow_draft=True,
            account_ref_pepper="p",
        )
    with pytest.raises(ValidationError, match="LOCAL_JWT_SECRET"):
        Settings(app_env="development", auth_mode="local", local_jwt_secret="short")


def test_logs_mask_emails_and_tokens() -> None:
    from app.core.logging import mask

    assert (
        mask("user nimal@example.com sent Bearer abc.def.ghi")
        == "user n***@example.com sent Bearer ***"
    )


def test_frontend_never_receives_secrets() -> None:
    """The deploy bundle must not contain server secrets (§9 frontend row).

    Matches real key shapes (prefix + long token); supabase-js itself contains the bare
    string "sb_secret_" in its key-type check, which is not a secret.
    """
    import re

    dist = ROOT / "frontend" / "dist"
    if not dist.exists():
        pytest.skip("frontend not built")
    pattern = re.compile(r"sb_secret_[A-Za-z0-9_-]{16,}|AIza[0-9A-Za-z_-]{30,}")
    for file in dist.rglob("*.js"):
        content = file.read_text(encoding="utf-8", errors="ignore")
        assert not pattern.search(content), file


__all__ = ["Path"]
