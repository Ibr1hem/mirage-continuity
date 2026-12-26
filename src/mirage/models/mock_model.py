"""In-memory mock model adapter — no network, no provider SDK.

Used by tests and by any scenario that wants deterministic, scripted model
behavior (spec section 47: "Cloud model adapter mocked", "Ollama adapter
mocked"). Responses are queued in advance; if nothing is queued,
`generate_text` fabricates a short deterministic string so callers that
don't care about exact wording still get something to work with.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, ValidationError

from mirage.models.prompts import parse_structured_output
from mirage.ports.model import (
    GenerationRequest,
    GenerationResult,
    ModelHealth,
    ModelUnavailableError,
    StructuredGenerationRequest,
    StructuredOutputInvalidError,
)


@dataclass
class _QueuedInvalidText:
    text: str


@dataclass
class MockModelAdapter:
    model_id: str = "mock:test"
    healthy: bool = True
    _text_responses: list[str] = field(default_factory=list)
    _structured_responses: list[BaseModel | _QueuedInvalidText] = field(default_factory=list)
    call_count: int = field(default=0, init=False)

    def queue_text(self, text: str) -> None:
        self._text_responses.append(text)

    def queue_structured(self, value: BaseModel) -> None:
        self._structured_responses.append(value)

    def queue_invalid_structured_text(self, raw_text: str) -> None:
        """Queue a response that will fail parsing/validation — used to
        test the retry-then-abstain path (spec section 13)."""
        self._structured_responses.append(_QueuedInvalidText(raw_text))

    async def health(self) -> ModelHealth:
        return ModelHealth(model_id=self.model_id, available=self.healthy, latency_ms=1)

    async def generate_text(self, request: GenerationRequest) -> GenerationResult:
        self.call_count += 1
        if not self.healthy:
            raise ModelUnavailableError(f"{self.model_id} is marked unhealthy")
        text = (
            self._text_responses.pop(0)
            if self._text_responses
            else f"mock response to: {request.prompt[:40]}"
        )
        return GenerationResult(text=text, model_id=self.model_id, latency_ms=1)

    async def generate_structured[T: BaseModel](
        self, request: StructuredGenerationRequest[T]
    ) -> T:
        if not self.healthy:
            raise ModelUnavailableError(f"{self.model_id} is marked unhealthy")

        attempts = request.max_retries + 1
        last_error: Exception | None = None
        for _ in range(attempts):
            self.call_count += 1
            queued: Any = self._structured_responses.pop(0) if self._structured_responses else None
            if isinstance(queued, request.response_model):
                return queued
            if isinstance(queued, _QueuedInvalidText):
                try:
                    return parse_structured_output(queued.text, request.response_model)
                except (ValueError, ValidationError) as exc:
                    last_error = exc
                    continue
            last_error = ValueError(f"no structured response queued on {self.model_id}")

        raise StructuredOutputInvalidError(
            f"{self.model_id} failed to produce a valid {request.response_model.__name__} "
            f"after {attempts} attempt(s)"
        ) from last_error
