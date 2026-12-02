"""Provider-agnostic LLM gateway over plain REST (OpenAI-compatible or Gemini).

Plain httpx instead of vendor SDKs keeps the surface small and stable, and lets
tests swap in an httpx.MockTransport. Every call has a timeout, is logged to
ai_calls, and returns parsed JSON validated by the caller's Pydantic model.
"""

from __future__ import annotations

import json
import logging
import time
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.domains.ai.models import AiCall

log = logging.getLogger(__name__)


class AIUnavailable(AppError):
    status_code = 503

    def __init__(self, message: str = "The AI service is unavailable right now. Please try again."):
        super().__init__(message, "ai_unavailable")


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclass
class ChatTurn:
    text: str | None
    tool_calls: list[ToolCall] = field(default_factory=list)
    raw_message: Any = None  # provider-specific message to append back into history


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0


def _strip_for_gemini(schema: dict) -> dict:
    """Gemini's responseSchema is an OpenAPI subset: no additionalProperties."""
    s = deepcopy(schema)

    def walk(node):
        if isinstance(node, dict):
            node.pop("additionalProperties", None)
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(s)
    return s


class LLMClient:
    def __init__(self, settings: Settings | None = None, transport: httpx.AsyncBaseTransport | None = None):
        self.s = settings or get_settings()
        self.provider = self.s.ai_provider
        self._transport = transport

    @property
    def model(self) -> str:
        return self.s.openai_model if self.provider == "openai" else self.s.gemini_model

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=self.s.ai_timeout_seconds, transport=self._transport)

    async def _post(self, url: str, payload: dict, headers: dict) -> tuple[dict, Usage]:
        try:
            async with self._client() as c:
                r = await c.post(url, json=payload, headers=headers)
        except httpx.HTTPError as e:
            raise AIUnavailable() from e
        if r.status_code == 429:
            raise AIUnavailable("The AI provider is rate limiting requests. Try again in a minute.")
        if r.status_code >= 400:
            log.warning("llm error %s: %s", r.status_code, r.text[:300])
            raise AIUnavailable()
        data = r.json()
        if self.provider == "openai":
            u = data.get("usage") or {}
            return data, Usage(u.get("prompt_tokens", 0), u.get("completion_tokens", 0))
        u = data.get("usageMetadata") or {}
        return data, Usage(u.get("promptTokenCount", 0), u.get("candidatesTokenCount", 0))

    # ---------- structured JSON ----------

    async def complete_json(
        self, *, system: str, prompt: str, schema: dict, schema_name: str, image_jpeg_b64: str | None = None
    ) -> tuple[dict, Usage]:
        if self.provider == "openai":
            content: Any = prompt
            if image_jpeg_b64:
                content = [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_jpeg_b64}", "detail": "low"}},
                ]
            payload = {
                "model": self.s.openai_vision_model if image_jpeg_b64 else self.s.openai_model,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}],
                "response_format": {"type": "json_schema", "json_schema": {"name": schema_name, "schema": schema, "strict": True}},
                "temperature": 0.4,
            }
            data, usage = await self._post(
                f"{self.s.openai_base_url}/chat/completions", payload, {"Authorization": f"Bearer {self.s.openai_api_key}"}
            )
            text = data["choices"][0]["message"].get("content") or "{}"
        elif self.provider == "gemini":
            parts: list[dict] = [{"text": prompt}]
            if image_jpeg_b64:
                parts.append({"inline_data": {"mime_type": "image/jpeg", "data": image_jpeg_b64}})
            payload = {
                "systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": parts}],
                "generationConfig": {"responseMimeType": "application/json", "responseSchema": _strip_for_gemini(schema), "temperature": 0.4},
            }
            data, usage = await self._post(self._gemini_url(), payload, {"x-goog-api-key": self.s.gemini_api_key or ""})
            text = data["candidates"][0]["content"]["parts"][0].get("text", "{}")
        else:
            raise RuntimeError("complete_json called in mock mode")
        try:
            return json.loads(text), usage
        except json.JSONDecodeError as e:
            raise AIUnavailable("The AI returned an unreadable answer. Please try again.") from e

    # ---------- tool calling ----------

    async def chat(self, *, system: str, history: list, tools: list[dict]) -> tuple[ChatTurn, Usage]:
        """history is provider-native; use user_message()/tool_result() helpers to build it."""
        if self.provider == "openai":
            payload = {
                "model": self.s.openai_model,
                "messages": [{"role": "system", "content": system}, *history],
                "tools": [{"type": "function", "function": t} for t in tools],
                "temperature": 0.3,
            }
            data, usage = await self._post(
                f"{self.s.openai_base_url}/chat/completions", payload, {"Authorization": f"Bearer {self.s.openai_api_key}"}
            )
            msg = data["choices"][0]["message"]
            calls = [
                ToolCall(tc["id"], tc["function"]["name"], json.loads(tc["function"].get("arguments") or "{}"))
                for tc in msg.get("tool_calls") or []
            ]
            return ChatTurn(msg.get("content"), calls, msg), usage
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": history,
            "tools": [{"functionDeclarations": [{**t, "parameters": _strip_for_gemini(t["parameters"])} for t in tools]}],
            "generationConfig": {"temperature": 0.3},
        }
        data, usage = await self._post(self._gemini_url(), payload, {"x-goog-api-key": self.s.gemini_api_key or ""})
        content = data["candidates"][0]["content"]
        calls, texts = [], []
        for i, p in enumerate(content.get("parts", [])):
            if "functionCall" in p:
                calls.append(ToolCall(str(i), p["functionCall"]["name"], p["functionCall"].get("args") or {}))
            elif "text" in p:
                texts.append(p["text"])
        return ChatTurn("".join(texts) or None, calls, content), usage

    def user_message(self, text: str) -> dict:
        return {"role": "user", "content": text} if self.provider == "openai" else {"role": "user", "parts": [{"text": text}]}

    def assistant_message(self, text: str) -> dict:
        return {"role": "assistant", "content": text} if self.provider == "openai" else {"role": "model", "parts": [{"text": text}]}

    def tool_results(self, calls: list[ToolCall], results: list[Any]) -> list[dict]:
        if self.provider == "openai":
            return [{"role": "tool", "tool_call_id": c.id, "content": json.dumps(r, default=str)} for c, r in zip(calls, results, strict=True)]
        return [{
            "role": "user",
            "parts": [{"functionResponse": {"name": c.name, "response": {"result": json.loads(json.dumps(r, default=str))}}} for c, r in zip(calls, results, strict=True)],
        }]

    def _gemini_url(self) -> str:
        return f"https://generativelanguage.googleapis.com/v1beta/models/{self.s.gemini_model}:generateContent"


async def record_call(db: AsyncSession, *, user_id: int | None, feature: str, client: LLMClient, usage: Usage | None, started: float, error: str | None = None) -> None:
    db.add(AiCall(
        user_id=user_id, feature=feature, provider=client.provider, model=client.model,
        input_tokens=usage.input_tokens if usage else 0, output_tokens=usage.output_tokens if usage else 0,
        latency_ms=int((time.perf_counter() - started) * 1000), ok=error is None, error=(error or None) and error[:300],
    ))
    await db.commit()


def get_llm() -> LLMClient:
    s = get_settings()
    if s.ai_provider == "openai" and not s.openai_api_key:
        raise AppError("AI_PROVIDER=openai but OPENAI_API_KEY is not set", "ai_misconfigured", 500)
    if s.ai_provider == "gemini" and not s.gemini_api_key:
        raise AppError("AI_PROVIDER=gemini but GEMINI_API_KEY is not set", "ai_misconfigured", 500)
    return LLMClient(s)
