"""Ollama local model adapter (spec section 14.2).

Provider HTTP calls are isolated to this module. An `httpx.AsyncClient` can
be injected for testing; when omitted, one is created per call against
`base_url`. Network/connection failures are surfaced as
`ModelUnavailableError`, not raw httpx exceptions, so callers never need to
know this adapter is HTTP-based underneath the `ModelAdapter` port.
"""

from __future__ import annotations

import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
from pydantic import BaseModel
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from mirage.models.prompts import generate_structured_via_retries
from mirage.ports.model import (
    GenerationRequest,
    GenerationResult,
    ModelHealth,
    ModelTimeoutError,
    ModelUnavailableError,
    StructuredGenerationRequest,
)

_TRANSIENT_EXCEPTIONS = (httpx.ConnectError, httpx.ReadError, httpx.RemoteProtocolError)


class OllamaModelAdapter:
    def __init__(
        self,
        model: str,
        base_url: str,
        timeout_seconds: float,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.model_id = f"ollama:{model}"
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds
        self._client = client

    @asynccontextmanager
    async def _http(self) -> AsyncIterator[httpx.AsyncClient]:
        if self._client is not None:
            yield self._client
            return
        async with httpx.AsyncClient(
            base_url=self._base_url, timeout=self._timeout_seconds
        ) as client:
            yield client

    async def health(self) -> ModelHealth:
        start = time.monotonic()
        try:
            async with self._http() as client:
                response = await client.get("/api/tags")
                response.raise_for_status()
                data = response.json()
        except httpx.TimeoutException as exc:
            return ModelHealth(
                model_id=self.model_id,
                available=False,
                error=f"Ollama at {self._base_url} timed out: {exc}",
            )
        except httpx.HTTPError as exc:
            return ModelHealth(
                model_id=self.model_id,
                available=False,
                error=f"Ollama unreachable at {self._base_url}: {exc}",
            )
        latency_ms = int((time.monotonic() - start) * 1000)

        names = {entry.get("name", "") for entry in data.get("models", [])}
        model_present = self._model in names or any(
            name.startswith(f"{self._model}:") or self._model.startswith(f"{name}:")
            for name in names
        )
        if not model_present:
            return ModelHealth(
                model_id=self.model_id,
                available=False,
                latency_ms=latency_ms,
                error=f"model '{self._model}' not found in local Ollama registry (have: {sorted(names)})",
            )
        return ModelHealth(model_id=self.model_id, available=True, latency_ms=latency_ms)

    async def generate_text(self, request: GenerationRequest) -> GenerationResult:
        payload: dict[str, Any] = {
            "model": self._model,
            "prompt": request.prompt,
            "stream": False,
            "options": {"temperature": request.temperature, "num_predict": request.max_tokens},
        }
        if request.system is not None:
            payload["system"] = request.system

        start = time.monotonic()
        try:
            data = await self._post_generate(payload)
        except httpx.TimeoutException as exc:
            raise ModelTimeoutError(
                f"{self.model_id} timed out after {self._timeout_seconds}s"
            ) from exc
        except httpx.HTTPError as exc:
            raise ModelUnavailableError(
                f"{self.model_id} unreachable at {self._base_url}: {exc}"
            ) from exc
        latency_ms = int((time.monotonic() - start) * 1000)
        return GenerationResult(
            text=data.get("response", ""), model_id=self.model_id, latency_ms=latency_ms
        )

    async def _post_generate(self, payload: dict[str, Any]) -> dict[str, Any]:
        @retry(
            retry=retry_if_exception_type(_TRANSIENT_EXCEPTIONS),
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=0.1, max=1.0),
            reraise=True,
        )
        async def _call() -> dict[str, Any]:
            async with self._http() as client:
                response = await client.post("/api/generate", json=payload)
                response.raise_for_status()
                return response.json()

        return await _call()

    async def generate_structured[T: BaseModel](
        self, request: StructuredGenerationRequest[T]
    ) -> T:
        return await generate_structured_via_retries(self.generate_text, request, self.model_id)
