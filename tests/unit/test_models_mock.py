from __future__ import annotations

import pytest
from pydantic import BaseModel

from mirage.models.mock_model import MockModelAdapter
from mirage.ports.model import (
    GenerationRequest,
    ModelUnavailableError,
    StructuredGenerationRequest,
    StructuredOutputInvalidError,
)


class Contact(BaseModel):
    name: str
    email: str


async def test_health_reports_healthy_by_default() -> None:
    adapter = MockModelAdapter()
    health = await adapter.health()
    assert health.available is True


async def test_health_respects_healthy_flag() -> None:
    adapter = MockModelAdapter(healthy=False)
    health = await adapter.health()
    assert health.available is False


async def test_generate_text_returns_queued_response() -> None:
    adapter = MockModelAdapter()
    adapter.queue_text("queued response")
    result = await adapter.generate_text(GenerationRequest(prompt="hi"))
    assert result.text == "queued response"


async def test_generate_text_fabricates_deterministic_default() -> None:
    adapter = MockModelAdapter()
    result = await adapter.generate_text(GenerationRequest(prompt="hello there"))
    assert "hello there" in result.text


async def test_unhealthy_adapter_raises_on_generate() -> None:
    adapter = MockModelAdapter(healthy=False)
    with pytest.raises(ModelUnavailableError):
        await adapter.generate_text(GenerationRequest(prompt="hi"))


async def test_generate_structured_returns_queued_model() -> None:
    adapter = MockModelAdapter()
    adapter.queue_structured(Contact(name="Ahmed", email="ahmed@example.test"))
    contact = await adapter.generate_structured(
        StructuredGenerationRequest(prompt="extract", response_model=Contact)
    )
    assert contact.name == "Ahmed"


async def test_generate_structured_recovers_from_invalid_then_valid() -> None:
    adapter = MockModelAdapter()
    adapter.queue_invalid_structured_text("not json")
    adapter.queue_structured(Contact(name="Ahmed", email="ahmed@example.test"))
    contact = await adapter.generate_structured(
        StructuredGenerationRequest(prompt="extract", response_model=Contact, max_retries=2)
    )
    assert contact.name == "Ahmed"


async def test_generate_structured_exhausts_retries_and_raises() -> None:
    adapter = MockModelAdapter()
    adapter.queue_invalid_structured_text("bad 1")
    adapter.queue_invalid_structured_text("bad 2")
    adapter.queue_invalid_structured_text("bad 3")
    with pytest.raises(StructuredOutputInvalidError):
        await adapter.generate_structured(
            StructuredGenerationRequest(prompt="extract", response_model=Contact, max_retries=2)
        )
