"""Ollama adapter tests using respx to mock HTTP calls — no real Ollama
instance required (spec section 47: "Ollama adapter mocked")."""

from __future__ import annotations

import httpx
import pytest
import respx

from mirage.models.local_ollama import OllamaModelAdapter
from mirage.ports.model import GenerationRequest, ModelTimeoutError, ModelUnavailableError

BASE_URL = "http://localhost:11434"


@respx.mock
async def test_health_reports_available_when_model_present() -> None:
    respx.get(f"{BASE_URL}/api/tags").mock(
        return_value=httpx.Response(200, json={"models": [{"name": "qwen3:4b"}]})
    )
    adapter = OllamaModelAdapter(model="qwen3:4b", base_url=BASE_URL, timeout_seconds=5)
    health = await adapter.health()
    assert health.available is True
    assert health.latency_ms is not None


@respx.mock
async def test_health_reports_unavailable_when_model_missing() -> None:
    respx.get(f"{BASE_URL}/api/tags").mock(
        return_value=httpx.Response(200, json={"models": [{"name": "llama3:8b"}]})
    )
    adapter = OllamaModelAdapter(model="qwen3:4b", base_url=BASE_URL, timeout_seconds=5)
    health = await adapter.health()
    assert health.available is False
    assert "qwen3:4b" in (health.error or "")


@respx.mock
async def test_health_reports_unreachable_on_connection_error() -> None:
    respx.get(f"{BASE_URL}/api/tags").mock(side_effect=httpx.ConnectError("refused"))
    adapter = OllamaModelAdapter(model="qwen3:4b", base_url=BASE_URL, timeout_seconds=5)
    health = await adapter.health()
    assert health.available is False
    assert "unreachable" in (health.error or "")


@respx.mock
async def test_generate_text_returns_response_field() -> None:
    respx.post(f"{BASE_URL}/api/generate").mock(
        return_value=httpx.Response(200, json={"model": "qwen3:4b", "response": "hi there", "done": True})
    )
    adapter = OllamaModelAdapter(model="qwen3:4b", base_url=BASE_URL, timeout_seconds=5)
    result = await adapter.generate_text(GenerationRequest(prompt="hello"))
    assert result.text == "hi there"
    assert result.model_id == "ollama:qwen3:4b"


@respx.mock
async def test_generate_text_raises_unavailable_on_persistent_connection_error() -> None:
    respx.post(f"{BASE_URL}/api/generate").mock(side_effect=httpx.ConnectError("refused"))
    adapter = OllamaModelAdapter(model="qwen3:4b", base_url=BASE_URL, timeout_seconds=5)
    with pytest.raises(ModelUnavailableError):
        await adapter.generate_text(GenerationRequest(prompt="hello"))


@respx.mock
async def test_generate_text_retries_transient_error_then_succeeds() -> None:
    route = respx.post(f"{BASE_URL}/api/generate")
    route.side_effect = [
        httpx.ConnectError("refused"),
        httpx.Response(200, json={"response": "recovered"}),
    ]
    adapter = OllamaModelAdapter(model="qwen3:4b", base_url=BASE_URL, timeout_seconds=5)
    result = await adapter.generate_text(GenerationRequest(prompt="hello"))
    assert result.text == "recovered"
    assert route.call_count == 2


@respx.mock
async def test_generate_text_timeout_raises_model_timeout_error() -> None:
    respx.post(f"{BASE_URL}/api/generate").mock(side_effect=httpx.ReadTimeout("too slow"))
    adapter = OllamaModelAdapter(model="qwen3:4b", base_url=BASE_URL, timeout_seconds=5)
    with pytest.raises(ModelTimeoutError):
        await adapter.generate_text(GenerationRequest(prompt="hello"))


@respx.mock
async def test_generate_structured_parses_json_response() -> None:
    from pydantic import BaseModel

    class Contact(BaseModel):
        name: str

    respx.post(f"{BASE_URL}/api/generate").mock(
        return_value=httpx.Response(200, json={"response": '{"name": "Ahmed"}'})
    )
    adapter = OllamaModelAdapter(model="qwen3:4b", base_url=BASE_URL, timeout_seconds=5)
    from mirage.ports.model import StructuredGenerationRequest

    contact = await adapter.generate_structured(
        StructuredGenerationRequest(prompt="extract", response_model=Contact)
    )
    assert contact.name == "Ahmed"
