"""Anthropic cloud model adapter (spec section 14.1).

Provider SDK usage is isolated to this module — nothing outside
`mirage.models` imports `anthropic`. A client can be injected for testing
(`client=...`); when omitted, one is built lazily from `api_key` on first
use, and a clear `ModelUnavailableError` is raised instead if no API key is
configured (spec section 49, Phase 03: "Cloud API absence produces clear
error").
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

from pydantic import BaseModel
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from mirage.models.prompts import generate_structured_via_retries
from mirage.ports.model import (
    GenerationRequest,
    GenerationResult,
    ModelHealth,
    ModelTimeoutError,
    ModelUnavailableError,
    StructuredGenerationRequest,
)

# Typed as `Any`, not a Protocol: the real anthropic.AsyncAnthropic exposes
# `messages` as a read-only property with an overloaded, provider-specific
# `create` signature that doesn't structurally match a hand-written
# Protocol without fighting pyright over property variance. Tests inject a
# minimal duck-typed fake (see tests/integration/test_model_anthropic.py);
# only the `.messages.create(**kwargs)` shape is actually relied upon here.
_AnthropicClientLike = Any


def _extract_text(message: Any) -> str:
    blocks = getattr(message, "content", [])
    return "".join(
        getattr(block, "text", "") for block in blocks if getattr(block, "type", "") == "text"
    )


def _is_transient(exc: BaseException) -> bool:
    """Retry only on connection/rate-limit errors — never on genuine
    request errors (bad model name, invalid params, etc.)."""
    try:
        import anthropic
    except ImportError:  # pragma: no cover - anthropic is a hard dependency
        return False
    return isinstance(exc, anthropic.APIConnectionError | anthropic.RateLimitError)


class AnthropicModelAdapter:
    def __init__(
        self,
        model: str,
        timeout_seconds: float,
        api_key: str | None,
        client: _AnthropicClientLike | None = None,
    ) -> None:
        self.model_id = f"anthropic:{model}"
        self._model = model
        self._timeout_seconds = timeout_seconds
        self._api_key = api_key
        self._client = client

    def _require_client(self) -> _AnthropicClientLike:
        if self._client is not None:
            return self._client
        if not self._api_key:
            raise ModelUnavailableError(
                "ANTHROPIC_API_KEY is not set; cannot reach the Anthropic cloud model. "
                "Set ANTHROPIC_API_KEY in the environment or .env file."
            )
        import anthropic

        self._client = anthropic.AsyncAnthropic(
            api_key=self._api_key, timeout=self._timeout_seconds
        )
        return self._client

    async def health(self) -> ModelHealth:
        if self._client is None and not self._api_key:
            return ModelHealth(
                model_id=self.model_id, available=False, error="ANTHROPIC_API_KEY not set"
            )
        start = time.monotonic()
        try:
            client = self._require_client()
            await self._create_message(
                client, prompt="ping", system=None, temperature=0.0, max_tokens=1
            )
        except Exception as exc:  # noqa: BLE001 - health check reports any failure, not just ours
            return ModelHealth(model_id=self.model_id, available=False, error=str(exc))
        latency_ms = int((time.monotonic() - start) * 1000)
        return ModelHealth(model_id=self.model_id, available=True, latency_ms=latency_ms)

    async def _create_message(
        self,
        client: _AnthropicClientLike,
        *,
        prompt: str,
        system: str | None,
        temperature: float,
        max_tokens: int,
    ) -> Any:
        kwargs: dict[str, Any] = {
            "model": self._model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system is not None:
            kwargs["system"] = system

        @retry(
            retry=retry_if_exception(_is_transient),
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=0.1, max=1.0),
            reraise=True,
        )
        async def _call() -> Any:
            return await client.messages.create(**kwargs)

        try:
            return await asyncio.wait_for(_call(), timeout=self._timeout_seconds)
        except TimeoutError as exc:
            raise ModelTimeoutError(
                f"{self.model_id} timed out after {self._timeout_seconds}s"
            ) from exc

    async def generate_text(self, request: GenerationRequest) -> GenerationResult:
        client = self._require_client()
        start = time.monotonic()
        message = await self._create_message(
            client,
            prompt=request.prompt,
            system=request.system,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
        )
        latency_ms = int((time.monotonic() - start) * 1000)
        return GenerationResult(
            text=_extract_text(message), model_id=self.model_id, latency_ms=latency_ms
        )

    async def generate_structured[T: BaseModel](
        self, request: StructuredGenerationRequest[T]
    ) -> T:
        return await generate_structured_via_retries(self.generate_text, request, self.model_id)
