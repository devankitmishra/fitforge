"""Exercises the real OpenAI/Gemini request+response handling against a fake HTTP transport."""

import json

import httpx

from app.core.config import Settings
from app.domains.ai.gateway import LLMClient


async def test_openai_tool_call_roundtrip():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen.append(body)
        assert request.headers["authorization"] == "Bearer sk-test"
        if len(seen) == 1:
            return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
                {"id": "c1", "type": "function", "function": {"name": "get_nutrition", "arguments": "{\"day\": \"2026-12-02\"}"}}]}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 10}})
        assert body["messages"][-1]["role"] == "tool"
        return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": "You've had 80 g protein."}}], "usage": {}})

    llm = LLMClient(Settings(ai_provider="openai", openai_api_key="sk-test"), transport=httpx.MockTransport(handler))
    history = [llm.user_message("protein today?")]
    turn, usage = await llm.chat(system="sys", history=history, tools=[{"name": "get_nutrition", "description": "d", "parameters": {"type": "object", "properties": {}}}])
    assert turn.tool_calls[0].name == "get_nutrition" and turn.tool_calls[0].arguments == {"day": "2026-12-02"}
    assert usage.input_tokens == 100
    history += [turn.raw_message, *llm.tool_results(turn.tool_calls, [{"protein": 80}])]
    turn2, _ = await llm.chat(system="sys", history=history, tools=[])
    assert turn2.text == "You've had 80 g protein."
    assert seen[0]["tools"][0]["type"] == "function"


async def test_gemini_structured_json_strips_additional_properties():
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert "additionalProperties" not in json.dumps(body["generationConfig"]["responseSchema"])
        assert body["contents"][0]["parts"][1]["inline_data"]["mime_type"] == "image/jpeg"
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "{\"items\": [], \"notes\": \"no food\"}"}]}}],
                                         "usageMetadata": {"promptTokenCount": 50, "candidatesTokenCount": 5}})

    llm = LLMClient(Settings(ai_provider="gemini", gemini_api_key="g-test"), transport=httpx.MockTransport(handler))
    data, usage = await llm.complete_json(system="s", prompt="p", schema={"type": "object", "additionalProperties": False, "properties": {}},
                                          schema_name="x", image_jpeg_b64="abc")
    assert data == {"items": [], "notes": "no food"}
    assert usage.input_tokens == 50


async def test_provider_errors_become_503():
    llm = LLMClient(Settings(ai_provider="openai", openai_api_key="k"), transport=httpx.MockTransport(lambda r: httpx.Response(429)))
    try:
        await llm.complete_json(system="s", prompt="p", schema={}, schema_name="x")
    except Exception as e:  # noqa: BLE001
        assert getattr(e, "status_code", None) == 503
    else:
        raise AssertionError("expected AIUnavailable")
