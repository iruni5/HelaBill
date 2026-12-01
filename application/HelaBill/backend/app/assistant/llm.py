"""LLM client interface and the Gemini adapter (§2: only the backend calls Gemini).

The provider sits behind ``LLMClient`` so tests use a scripted fake and another
provider could be swapped in. Function calling is driven manually (automatic
function calling is disabled) so our code executes every tool.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from app.core.config import Settings


class LLMUnavailable(Exception):
    """Provider unreachable, timed out, rejected the key or hit its quota."""


@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]  # JSON schema


@dataclass
class ToolCall:
    name: str
    args: dict[str, Any]


@dataclass
class ChatMessage:
    role: Literal["user", "assistant", "tool"]
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_name: str | None = None
    tool_result: Any = None
    raw: Any = None  # provider-native content (keeps e.g. Gemini thought signatures)


@dataclass
class LLMTurn:
    text: str
    tool_calls: list[ToolCall]
    model: str
    tokens_in: int | None = None
    tokens_out: int | None = None
    raw: Any = None


class LLMClient(Protocol):
    model: str

    async def generate(
        self, system: str, messages: list[ChatMessage], tools: list[ToolSpec] | None
    ) -> LLMTurn: ...


class GeminiClient:
    def __init__(self, settings: Settings) -> None:
        if not settings.ai_configured:
            raise LLMUnavailable("GEMINI_API_KEY / GEMINI_CHAT_MODEL not configured")
        from google import genai

        self._client = genai.Client(api_key=settings.gemini_api_key.get_secret_value())
        self.model = settings.gemini_chat_model
        self._timeout = settings.ai_timeout_seconds

    def _contents(self, messages: list[ChatMessage]) -> list[Any]:
        from google.genai import types

        contents: list[Any] = []
        for message in messages:
            if message.raw is not None:
                contents.append(message.raw)
            elif message.role == "user":
                contents.append(
                    types.Content(role="user", parts=[types.Part.from_text(text=message.content)])
                )
            elif message.role == "assistant":
                parts = [
                    types.Part.from_function_call(name=c.name, args=c.args)
                    for c in message.tool_calls
                ] or [types.Part.from_text(text=message.content)]
                contents.append(types.Content(role="model", parts=parts))
            else:
                contents.append(
                    types.Content(
                        role="user",
                        parts=[
                            types.Part.from_function_response(
                                name=message.tool_name or "tool",
                                response={"result": message.tool_result},
                            )
                        ],
                    )
                )
        return contents

    async def generate(
        self, system: str, messages: list[ChatMessage], tools: list[ToolSpec] | None
    ) -> LLMTurn:
        from google.genai import types

        config = types.GenerateContentConfig(
            system_instruction=system,
            temperature=0.2,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            tools=[
                types.Tool(
                    function_declarations=[
                        types.FunctionDeclaration(
                            name=t.name,
                            description=t.description,
                            parameters_json_schema=t.parameters,
                        )
                        for t in tools
                    ]
                )
            ]
            if tools
            else None,
        )
        try:
            response = await asyncio.wait_for(
                self._client.aio.models.generate_content(
                    model=self.model, contents=self._contents(messages), config=config
                ),
                timeout=self._timeout,
            )
        except Exception as exc:  # timeout, quota (429), auth, network
            raise LLMUnavailable(type(exc).__name__) from exc
        calls = [
            ToolCall(c.name or "", dict(c.args or {})) for c in (response.function_calls or [])
        ]
        raw = response.candidates[0].content if response.candidates else None
        text = ""
        if not calls:
            try:
                text = response.text or ""
            except ValueError:
                text = ""
        usage = response.usage_metadata
        return LLMTurn(
            text=text,
            tool_calls=calls,
            model=self.model,
            raw=raw,
            tokens_in=usage.prompt_token_count if usage else None,
            tokens_out=usage.candidates_token_count if usage else None,
        )


_override: LLMClient | None = None


def set_llm_override(client: LLMClient | None) -> None:
    """Tests inject a fake client here."""
    global _override
    _override = client


def get_llm(settings: Settings) -> LLMClient:
    if _override is not None:
        return _override
    return GeminiClient(settings)
