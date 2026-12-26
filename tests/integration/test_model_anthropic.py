"""Anthropic adapter tests using an injected fake client double — no real
network calls, no API key required (spec section 47: "Cloud model adapter
mocked")."""

from __future__ import annotations

import asyncio
import inspect
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx
import pytest
from pydantic import BaseModel

from mirage.models.cloud_anthropic import AnthropicModelAdapter
from mirage.ports.model import (
    GenerationRequest,
    ModelTimeoutError,
    ModelUnavailableError,
    StructuredGenerationRequest,
    StructuredOutputInvalidError,
)


def _text_message(text: str) -> SimpleNamespace:
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)])


class _FakeMessages:
    def __init__(self, responses: list[Any]) -> None:
        self._responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    async def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        item = self._responses.pop(0)
        if isinstance(item, BaseException):
            raise item
        if inspect.iscoroutinefunction(item):
            return await item()
        return item


class _FakeClient:
    def __init__(self, responses: list[Any]) -> None:
        self.messages = _FakeMessages(responses)


class Contact(BaseModel):
    name: str
    email: str


def test_missing_api_key_raises_clear_unavailable_error() -> None:
    adapter = AnthropicModelAdapter(model="claude-sonnet-5", timeout_seconds=5, api_key=None)
    with pytest.raises(ModelUnavailableError, match="ANTHROPIC_API_KEY"):
        adapter._require_client()


async def test_health_reports_unavailable_without_api_key() -> None:
    adapter = AnthropicModelAdapter(model="claude-sonnet-5", timeout_seconds=5, api_key=None)
    health = await adapter.health()
    assert health.available is False
    assert "ANTHROPIC_API_KEY" in (health.error or "")


async def test_health_reports_available_when_client_responds() -> None:
    client = _FakeClient([_text_message("pong")])
    adapter = AnthropicModelAdapter(
        model="claude-sonnet-5", timeout_seconds=5, api_key=None, client=client
    )
    health = await adapter.health()
    assert health.available is True
    assert health.latency_ms is not None


async def test_health_reports_error_from_client_exception() -> None:
    client = _FakeClient([RuntimeError("boom")])
    adapter = AnthropicModelAdapter(
        model="claude-sonnet-5", timeout_seconds=5, api_key=None, client=client
    )
    health = await adapter.health()
    assert health.available is False
    assert "boom" in (health.error or "")


async def test_generate_text_extracts_text_from_content_blocks() -> None:
    client = _FakeClient([_text_message("hello world")])
    adapter = AnthropicModelAdapter(
        model="claude-sonnet-5", timeout_seconds=5, api_key=None, client=client
    )
    result = await adapter.generate_text(GenerationRequest(prompt="say hi"))
    assert result.text == "hello world"
    assert result.model_id == "anthropic:claude-sonnet-5"


async def test_generate_text_omits_system_kwarg_when_not_set() -> None:
    client = _FakeClient([_text_message("ok")])
    adapter = AnthropicModelAdapter(
        model="claude-sonnet-5", timeout_seconds=5, api_key=None, client=client
    )
    await adapter.generate_text(GenerationRequest(prompt="hi"))
    assert "system" not in client.messages.calls[0]


async def test_generate_text_includes_system_kwarg_when_set() -> None:
    client = _FakeClient([_text_message("ok")])
    adapter = AnthropicModelAdapter(
        model="claude-sonnet-5", timeout_seconds=5, api_key=None, client=client
    )
    await adapter.generate_text(GenerationRequest(prompt="hi", system="be terse"))
    assert client.messages.calls[0]["system"] == "be terse"


async def test_transient_connection_error_is_retried_then_succeeds() -> None:
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    client = _FakeClient(
        [
            anthropic.APIConnectionError(request=request),
            anthropic.APIConnectionError(request=request),
            _text_message("recovered"),
        ]
    )
    adapter = AnthropicModelAdapter(
        model="claude-sonnet-5", timeout_seconds=5, api_key=None, client=client
    )
    result = await adapter.generate_text(GenerationRequest(prompt="hi"))
    assert result.text == "recovered"
    assert len(client.messages.calls) == 3


async def test_non_transient_error_is_not_retried() -> None:
    client = _FakeClient([ValueError("bad request"), _text_message("should not reach")])
    adapter = AnthropicModelAdapter(
        model="claude-sonnet-5", timeout_seconds=5, api_key=None, client=client
    )
    with pytest.raises(ValueError, match="bad request"):
        await adapter.generate_text(GenerationRequest(prompt="hi"))
    assert len(client.messages.calls) == 1


async def test_timeout_raises_model_timeout_error() -> None:
    async def _slow() -> Any:
        await asyncio.sleep(0.3)
        return _text_message("too late")

    client = _FakeClient([_slow])
    adapter = AnthropicModelAdapter(
        model="claude-sonnet-5", timeout_seconds=0.05, api_key=None, client=client
    )
    with pytest.raises(ModelTimeoutError):
        await adapter.generate_text(GenerationRequest(prompt="hi"))


async def test_generate_structured_parses_valid_json_response() -> None:
    client = _FakeClient([_text_message('{"name": "Ahmed", "email": "ahmed@example.test"}')])
    adapter = AnthropicModelAdapter(
        model="claude-sonnet-5", timeout_seconds=5, api_key=None, client=client
    )
    contact = await adapter.generate_structured(
        StructuredGenerationRequest(prompt="extract contact", response_model=Contact)
    )
    assert contact == Contact(name="Ahmed", email="ahmed@example.test")


async def test_generate_structured_retries_then_succeeds() -> None:
    client = _FakeClient(
        [
            _text_message("not json at all"),
            _text_message('{"name": "Ahmed", "email": "ahmed@example.test"}'),
        ]
    )
    adapter = AnthropicModelAdapter(
        model="claude-sonnet-5", timeout_seconds=5, api_key=None, client=client
    )
    contact = await adapter.generate_structured(
        StructuredGenerationRequest(prompt="extract contact", response_model=Contact, max_retries=2)
    )
    assert contact.name == "Ahmed"


async def test_generate_structured_abstains_after_exhausting_retries() -> None:
    client = _FakeClient([_text_message("nope"), _text_message("still nope"), _text_message("nope again")])
    adapter = AnthropicModelAdapter(
        model="claude-sonnet-5", timeout_seconds=5, api_key=None, client=client
    )
    with pytest.raises(StructuredOutputInvalidError):
        await adapter.generate_structured(
            StructuredGenerationRequest(prompt="extract contact", response_model=Contact, max_retries=2)
        )
    assert len(client.messages.calls) == 3
