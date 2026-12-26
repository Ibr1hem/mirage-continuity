"""Model adapter port (spec section 14.3).

Pure interface: only Pydantic (already used throughout the domain layer,
not treated as an infrastructure SDK) and the standard library. No domain
class may import provider SDKs (Anthropic, Ollama) — those live only in
`mirage.models.*`, which implements this Protocol.
"""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, ConfigDict


class ModelError(Exception):
    """Base class for all model adapter errors."""


class ModelUnavailableError(ModelError):
    """Raised when a model cannot be reached at all: missing credentials,
    connection refused, health check failed. Spec section 49 (Phase 03):
    'Cloud API absence produces clear error' — this is that error."""


class ModelTimeoutError(ModelError):
    """Raised when a model call exceeds its configured timeout."""


class StructuredOutputInvalidError(ModelError):
    """Raised when structured generation still fails Pydantic validation
    after exhausting retries (spec section 13: retry at most twice, then
    the caller — the interpreter service, Phase 04 — must abstain)."""


class ModelHealth(BaseModel):
    model_id: str
    available: bool
    latency_ms: int | None = None
    error: str | None = None


class GenerationRequest(BaseModel):
    prompt: str
    system: str | None = None
    temperature: float = 0.2
    max_tokens: int = 1024


class GenerationResult(BaseModel):
    text: str
    model_id: str
    latency_ms: int


class StructuredGenerationRequest[T: BaseModel](BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    prompt: str
    response_model: type[T]
    system: str | None = None
    temperature: float = 0.0
    max_tokens: int = 1024
    max_retries: int = 2


class ModelAdapter(Protocol):
    model_id: str

    async def health(self) -> ModelHealth: ...
    async def generate_text(self, request: GenerationRequest) -> GenerationResult: ...
    async def generate_structured[T: BaseModel](
        self, request: StructuredGenerationRequest[T]
    ) -> T: ...
