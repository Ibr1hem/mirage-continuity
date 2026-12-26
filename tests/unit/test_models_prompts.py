from __future__ import annotations

import pytest
from pydantic import BaseModel

from mirage.models.prompts import (
    build_structured_prompt,
    extract_json_object,
    generate_structured_via_retries,
    parse_structured_output,
)
from mirage.ports.model import (
    GenerationResult,
    StructuredGenerationRequest,
    StructuredOutputInvalidError,
)


class Contact(BaseModel):
    name: str
    email: str


def test_build_structured_prompt_includes_schema() -> None:
    prompt = build_structured_prompt("Extract the contact", Contact)
    assert "Extract the contact" in prompt
    assert "email" in prompt
    assert "JSON Schema" in prompt


def test_extract_json_object_from_plain_json() -> None:
    text = '{"name": "Ahmed", "email": "ahmed@example.test"}'
    assert extract_json_object(text) == text


def test_extract_json_object_ignores_surrounding_prose() -> None:
    text = 'Sure, here is the JSON:\n{"name": "Ahmed", "email": "a@b.test"}\nHope that helps!'
    assert extract_json_object(text) == '{"name": "Ahmed", "email": "a@b.test"}'


def test_extract_json_object_handles_nested_braces() -> None:
    text = '{"outer": {"inner": 1}, "name": "x"}'
    assert extract_json_object(text) == text


def test_extract_json_object_ignores_braces_inside_strings() -> None:
    text = '{"name": "a } weird } string", "email": "x@y.test"}'
    assert extract_json_object(text) == text


def test_extract_json_object_raises_on_no_json() -> None:
    with pytest.raises(ValueError, match="no JSON object"):
        extract_json_object("no json here at all")


def test_extract_json_object_raises_on_unterminated_object() -> None:
    with pytest.raises(ValueError, match="unterminated"):
        extract_json_object('{"name": "Ahmed"')


def test_parse_structured_output_validates_against_model() -> None:
    contact = parse_structured_output(
        '{"name": "Ahmed", "email": "ahmed@example.test"}', Contact
    )
    assert contact.name == "Ahmed"


async def test_generate_structured_via_retries_succeeds_first_try() -> None:
    async def fake_generate_text(request):
        return GenerationResult(
            text='{"name": "Ahmed", "email": "ahmed@example.test"}',
            model_id="fake:1",
            latency_ms=1,
        )

    request = StructuredGenerationRequest(prompt="extract", response_model=Contact)
    contact = await generate_structured_via_retries(fake_generate_text, request, "fake:1")
    assert contact.name == "Ahmed"


async def test_generate_structured_via_retries_exhausts_and_raises() -> None:
    async def fake_generate_text(request):
        return GenerationResult(text="not json", model_id="fake:1", latency_ms=1)

    request = StructuredGenerationRequest(prompt="extract", response_model=Contact, max_retries=1)
    with pytest.raises(StructuredOutputInvalidError):
        await generate_structured_via_retries(fake_generate_text, request, "fake:1")
