"""Answering one assistant message (§7 "Request flow for one assistant message").

quota → context (minimised: no names, addresses or account numbers) → up to 3
read-only tool rounds → numeric + citation guards (with one regeneration) →
SSE events → persist with citations, tool calls, model and token counts.
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from tariff_engine import TariffEngineError

from app.core.config import Settings
from app.core.errors import ApiError
from app.db import repositories as repo
from app.db.models import Bill, Conversation, Message
from app.db.session import sessionmaker
from app.rag.retriever import get_embedder, retrieve
from app.services import bills as bill_service
from app.services.tariffs import get_tariff_service

from .guards import (
    apply_citation_guard,
    collect_numbers,
    drop_unverified_sentences,
    unverified_figures,
)
from .llm import ChatMessage, LLMClient, LLMUnavailable, ToolCall, ToolSpec

log = logging.getLogger("helabill.assistant")
PROMPT = (Path(__file__).parent / "prompts" / "system.md").read_text(encoding="utf-8")
LANG_NAMES = {"en": "English", "si": "Sinhala (සිංහල)", "ta": "Tamil (தமிழ்)"}
MAX_TOOL_ROUNDS = 3
HISTORY_MESSAGES = 6

TOOLS = [
    ToolSpec(
        "get_bill_summary",
        "The user's confirmed bill and its latest HelaBill calculation.",
        {"type": "object", "properties": {"bill_id": {"type": "string"}}, "required": ["bill_id"]},
    ),
    ToolSpec(
        "list_recent_bills",
        "The user's most recent bills: periods, units and totals.",
        {"type": "object", "properties": {"n": {"type": "integer", "minimum": 1, "maximum": 12}}},
    ),
    ToolSpec(
        "calculate",
        "Calculate a domestic bill with HelaBill's tariff engine.",
        {
            "type": "object",
            "properties": {
                "units_kwh": {"type": "string", "description": "units as a decimal string"},
                "period_start": {"type": "string", "description": "YYYY-MM-DD"},
                "period_end": {"type": "string", "description": "YYYY-MM-DD (exclusive)"},
            },
            "required": ["units_kwh", "period_start", "period_end"],
        },
    ),
    ToolSpec(
        "compare_bills",
        "Compare two of the user's bills (deltas computed by HelaBill).",
        {
            "type": "object",
            "properties": {"a": {"type": "string"}, "b": {"type": "string"}},
            "required": ["a", "b"],
        },
    ),
    ToolSpec(
        "search_knowledge",
        "Search curated official documents (PUCSL, CEB, laws) and "
        "HelaBill explainers. Returns chunks with citation IDs.",
        {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "as_of_date": {"type": "string", "description": "optional YYYY-MM-DD"},
            },
            "required": ["query"],
        },
    ),
]


@dataclass
class TurnState:
    citations: dict[str, dict[str, Any]] = field(default_factory=dict)
    tool_results: list[Any] = field(default_factory=list)
    tool_log: list[dict[str, Any]] = field(default_factory=list)


async def check_and_count_quota(
    session: AsyncSession, user_id: uuid.UUID, settings: Settings
) -> int:
    """Atomically count one request; raise 429 when the user's daily cap is reached."""
    today = datetime.now(UTC).date()
    global_count = await session.scalar(
        text("select coalesce(sum(requests), 0) from ai_usage where day = :d").bindparams(d=today)
    )
    if int(global_count or 0) >= settings.ai_global_daily_limit:
        raise ApiError(
            429,
            "AI_DAILY_LIMIT",
            "The assistant has reached today's limit. Try tomorrow.",
            headers={"Retry-After": "3600"},
        )
    count = await session.scalar(
        text("""
        insert into ai_usage (user_id, day, requests) values (:u, :d, 1)
        on conflict (user_id, day) do update set requests = ai_usage.requests + 1
        where ai_usage.requests < :limit
        returning requests"""),
        {"u": user_id, "d": today, "limit": settings.ai_daily_limit_per_user},
    )
    if count is None:
        raise ApiError(
            429,
            "AI_DAILY_LIMIT",
            "You have used today's questions. Try again tomorrow.",
            {"daily_limit": settings.ai_daily_limit_per_user},
            headers={"Retry-After": "3600"},
        )
    await session.commit()
    return int(count)


async def usage_today(session: AsyncSession, user_id: uuid.UUID) -> int:
    value = await session.scalar(
        text("select requests from ai_usage where user_id = :u and day = :d"),
        {"u": user_id, "d": datetime.now(UTC).date()},
    )
    return int(value or 0)


async def _bill_context(
    session: AsyncSession, user_id: uuid.UUID, bill_id: uuid.UUID, settings: Settings
) -> dict[str, Any]:
    bill = await repo.get_owned(session, Bill, bill_id, user_id, "Bill")
    calc = await repo.latest_calculation(session, bill.id, user_id)
    summary = bill_service.bill_summary(bill, calc)
    tariffs = get_tariff_service(settings)
    calc_api = bill_service.calculation_to_api(tariffs, calc) if calc else None
    return {  # minimised: no account numbers, names or addresses (§7 step 2)
        "bill": {
            k: summary[k]
            for k in (
                "id",
                "period_start",
                "period_end",
                "days",
                "units_kwh",
                "printed_total",
                "calculated_total",
                "difference",
                "daily_avg_kwh",
                "is_estimate",
            )
        },
        "calculation": {
            k: calc_api[k]
            for k in (
                "total",
                "energy_total",
                "fixed_total",
                "levy_total",
                "is_estimate",
                "warnings",
                "line_items",
                "tariff_versions",
            )
        }
        if calc_api
        else None,
    }


async def _run_tool(
    call: ToolCall,
    session: AsyncSession,
    user_id: uuid.UUID,
    settings: Settings,
    state: TurnState,
    language: str,
) -> Any:
    args = call.args or {}
    try:
        if call.name == "get_bill_summary":
            return await _bill_context(session, user_id, uuid.UUID(str(args["bill_id"])), settings)
        if call.name == "list_recent_bills":
            n = max(1, min(int(args.get("n", 6)), 12))
            bills = await repo.list_bills(session, user_id, limit=n)
            calcs = await repo.latest_calculations_for(session, user_id, [b.id for b in bills])
            return [bill_service.bill_summary(b, calcs.get(b.id)) for b in bills]
        if call.name == "calculate":
            tariffs = get_tariff_service(settings)
            result = tariffs.calculate(
                "DOMESTIC",
                date.fromisoformat(str(args["period_start"])),
                date.fromisoformat(str(args["period_end"])),
                Decimal(str(args["units_kwh"])),
            )
            data = tariffs.serialize_result(result)
            return {
                k: data[k]
                for k in (
                    "total",
                    "energy_total",
                    "fixed_total",
                    "levy_total",
                    "is_estimate",
                    "warnings",
                    "line_items",
                    "tariff_versions",
                )
            }
        if call.name == "compare_bills":
            a = await repo.get_owned(session, Bill, str(args["a"]), user_id, "Bill")
            b = await repo.get_owned(session, Bill, str(args["b"]), user_id, "Bill")
            calcs = await repo.latest_calculations_for(session, user_id, [a.id, b.id])
            sa, sb = (
                bill_service.bill_summary(a, calcs.get(a.id)),
                bill_service.bill_summary(b, calcs.get(b.id)),
            )
            return {"a": sa, "b": sb, "deltas": bill_service.compare_summaries(sa, sb)}
        if call.name == "search_knowledge":
            as_of = date.fromisoformat(args["as_of_date"]) if args.get("as_of_date") else None
            results, _mode = await retrieve(
                session,
                str(args.get("query", ""))[:500],
                embedder=get_embedder(settings),
                as_of=as_of,
            )
            if results and results[0].score < settings.knowledge_min_score:
                results = []
            chunks = []
            for item in results:
                cid = next(
                    (k for k, v in state.citations.items() if v["chunk_id"] == item.chunk_id), None
                )
                if cid is None:
                    cid = f"c{len(state.citations) + 1}"
                    state.citations[cid] = {
                        "id": cid,
                        "chunk_id": item.chunk_id,
                        "document_id": item.document_id,
                        "title": item.title,
                        "publisher": item.publisher,
                        "published_on": item.published_on.isoformat()
                        if item.published_on
                        else None,
                        "url": item.url,
                        "page": item.page,
                        "section": item.section,
                        "snippet": item.snippet(),
                    }
                chunks.append(
                    {
                        "citation_id": cid,
                        "title": item.title,
                        "publisher": item.publisher,
                        "published_on": state.citations[cid]["published_on"],
                        "page": item.page,
                        "text": item.content[:2500],
                    }
                )
            return {
                "chunks": chunks,
                "note": "No relevant official text found."
                if not chunks
                else "Quote facts from these chunks and cite them as [citation_id].",
            }
    except ApiError as exc:
        return {"error": exc.code, "message": exc.message}
    except TariffEngineError as exc:
        return {"error": exc.code, "message": exc.message}
    except (KeyError, ValueError, TypeError) as exc:
        return {"error": "BAD_TOOL_ARGUMENTS", "message": str(exc)[:200]}
    return {"error": "UNKNOWN_TOOL"}


def _sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


async def answer_stream(
    llm: LLMClient,
    settings: Settings,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    content: str,
    bill_id: uuid.UUID | None,
    requests_today: int,
) -> AsyncIterator[str]:
    """SSE generator. Opens its own DB session because it outlives the request handler."""
    async with sessionmaker()() as session:
        conversation = await repo.get_owned(session, Conversation, conversation_id, user_id)
        async for event in _answer(
            session, llm, settings, user_id, conversation, content, bill_id, requests_today
        ):
            yield event


async def _answer(
    session: AsyncSession,
    llm: LLMClient,
    settings: Settings,
    user_id: uuid.UUID,
    conversation: Conversation,
    content: str,
    bill_id: uuid.UUID | None,
    requests_today: int,
) -> AsyncIterator[str]:
    state = TurnState()
    language = conversation.language
    system = PROMPT.replace("{language}", LANG_NAMES.get(language, "English"))
    context: dict[str, Any] | None = None
    if bill_id is not None:
        context = await _bill_context(session, user_id, bill_id, settings)
        system += "\n\nBill context (validated by the user, computed by HelaBill):\n" + json.dumps(
            context, ensure_ascii=False, default=str
        )

    history_rows = (
        await session.scalars(
            select(Message)
            .where(
                Message.conversation_id == conversation.id, Message.role.in_(["user", "assistant"])
            )
            .order_by(Message.id.desc())
            .limit(HISTORY_MESSAGES)
        )
    ).all()
    messages = [ChatMessage(role=m.role, content=m.content) for m in reversed(history_rows)]  # type: ignore[arg-type]
    session.add(Message(conversation_id=conversation.id, role="user", content=content))
    if conversation.title is None:
        conversation.title = content[:60]
    conversation.updated_at = datetime.now(UTC)
    await session.commit()
    messages.append(ChatMessage(role="user", content=content))

    tokens_in = tokens_out = 0
    model = llm.model
    try:
        turn = None
        for round_no in range(MAX_TOOL_ROUNDS + 1):
            turn = await llm.generate(
                system, messages, TOOLS if round_no < MAX_TOOL_ROUNDS else None
            )
            tokens_in += turn.tokens_in or 0
            tokens_out += turn.tokens_out or 0
            if not turn.tool_calls:
                break
            messages.append(ChatMessage(role="assistant", tool_calls=turn.tool_calls, raw=turn.raw))
            for call in turn.tool_calls:
                yield _sse("tool", {"name": call.name})
                result = await _run_tool(call, session, user_id, settings, state, language)
                state.tool_results.append(result)
                state.tool_log.append({"name": call.name, "args": call.args})
                messages.append(ChatMessage(role="tool", tool_name=call.name, tool_result=result))
        assert turn is not None
        answer = turn.text.strip()

        allowed = collect_numbers(state.tool_results, context or {}, content)
        bad = unverified_figures(answer, allowed)
        if bad:  # regenerate once with a correction note (§7 step 5)
            messages.append(ChatMessage(role="assistant", content=answer))
            messages.append(
                ChatMessage(
                    role="user",
                    content=(
                        "Correction: these figures do not appear in any tool result: "
                        + ", ".join(sorted(set(bad)))
                        + ". Rewrite the answer using only figures returned "
                        "by the tools, or call a tool to get them."
                    ),
                )
            )
            retry = await llm.generate(system, messages, None)
            tokens_in += retry.tokens_in or 0
            tokens_out += retry.tokens_out or 0
            answer = retry.text.strip()
        answer, numeric_removed = drop_unverified_sentences(answer, allowed)
        report = apply_citation_guard(answer, set(state.citations))
        final = report.text or (
            "I can't confirm that from the official sources I have. Please check with PUCSL "
            "(www.pucsl.gov.lk)."
        )
    except LLMUnavailable:
        yield _sse(
            "error",
            {"code": "AI_UNAVAILABLE", "message": "The assistant is temporarily unavailable."},
        )
        return

    citations = [state.citations[cid] for cid in report.cited_ids]
    for citation in citations:
        yield _sse("citation", citation)
    for piece in re.findall(r"\S+\s*|\s+", final):
        yield _sse("token", {"text": piece})
    message = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=final,
        citations=citations,
        tool_calls=state.tool_log,
        model=model,
        tokens_in=tokens_in or None,
        tokens_out=tokens_out or None,
    )
    session.add(message)
    await session.commit()
    yield _sse(
        "done",
        {
            "message_id": message.id,
            "content": final,
            "citations": citations,
            "usage": {
                "requests_today": requests_today,
                "daily_limit": settings.ai_daily_limit_per_user,
            },
            "guard": {
                "numeric_removed": numeric_removed,
                "citations_removed": report.citations_removed,
            },
        },
    )
