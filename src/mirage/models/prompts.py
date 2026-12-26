"""Structured-output prompting and parsing shared by every model adapter.

Neither Anthropic nor Ollama is asked to use provider-specific "guaranteed
JSON" machinery here (e.g. Claude tool-forcing) — this prototype uses the
simpler, provider-independent approach of instructing the model to emit a
JSON object and then extracting + validating it, retrying on failure. That
keeps `generate_structured` identical in shape across adapters and testable
without depending on provider-specific schema features.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from pydantic import BaseModel, ValidationError

from mirage.ports.model import (
    GenerationRequest,
    GenerationResult,
    StructuredGenerationRequest,
    StructuredOutputInvalidError,
)


def build_structured_prompt[T: BaseModel](base_prompt: str, response_model: type[T]) -> str:
    schema = response_model.model_json_schema()
    return (
        f"{base_prompt}\n\n"
        "Respond with a single JSON object only — no prose, no markdown code "
        "fences — matching exactly this JSON Schema:\n"
        f"{schema}"
    )


def extract_json_object(text: str) -> str:
    """Extract the first balanced `{...}` object from arbitrary model
    output (tolerating markdown code fences or leading/trailing prose)."""
    start = text.find("{")
    if start == -1:
        raise ValueError("no JSON object found in model output")

    depth = 0
    in_string = False
    escape = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]

    raise ValueError("unterminated JSON object in model output")


def parse_structured_output[T: BaseModel](text: str, response_model: type[T]) -> T:
    json_text = extract_json_object(text)
    return response_model.model_validate_json(json_text)


async def generate_structured_via_retries[T: BaseModel](
    generate_text: Callable[[GenerationRequest], Awaitable[GenerationResult]],
    request: StructuredGenerationRequest[T],
    model_id: str,
) -> T:
    """Shared retry loop: build a structured prompt, call `generate_text`,
    attempt to parse+validate, retry up to `request.max_retries` times on
    failure (spec section 13: 'retry invalid structured output at most
    twice'), then raise `StructuredOutputInvalidError`."""
    attempts = request.max_retries + 1
    last_error: Exception | None = None
    prompt = build_structured_prompt(request.prompt, request.response_model)

    for _ in range(attempts):
        result = await generate_text(
            GenerationRequest(
                prompt=prompt,
                system=request.system,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
            )
        )
        try:
            return parse_structured_output(result.text, request.response_model)
        except (ValueError, ValidationError) as exc:
            last_error = exc
            continue

    raise StructuredOutputInvalidError(
        f"{model_id} failed to produce a valid {request.response_model.__name__} "
        f"after {attempts} attempt(s)"
    ) from last_error
