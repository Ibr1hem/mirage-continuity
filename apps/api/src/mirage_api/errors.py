"""Shared API error envelope and exception handlers.

Every handler below returns the same `ErrorEnvelope` shape with the
request's `X-Request-ID` (set by `mirage_api.middleware.RequestIDMiddleware`)
attached, so a client-visible failure can always be traced to one request in
server logs. Domain/application exceptions are mapped to a status code that
reflects what actually went wrong (404 missing row, 409 invalid state or a
structural invariant refusing to proceed, 422 validation, 502/504 upstream
model failure) — never flattened to a bare 500, and never silently
swallowed. `LedgerTamperError` in particular must surface clearly: hiding a
detected tamper behind a generic error would defeat the point of detecting
it at all.
"""

from __future__ import annotations

from pydantic import BaseModel
from starlette.requests import Request
from starlette.responses import JSONResponse

from mirage.application.experiment_service import ExperimentNotFoundError
from mirage.application.task_service import (
    InvalidTaskStateError,
    TaskNotFoundError,
    UnsupportedEffectActionError,
)
from mirage.continuity.capsule_validator import CapsuleValidationError
from mirage.domain.errors import (
    DomainValidationError,
    InvalidStateTransitionError,
    MirageDomainError,
)
from mirage.execution.lease_authority import LeaseValidationError
from mirage.execution.tool_gateway import BlindRetryError, ToolNotFoundError
from mirage.observability.logging import get_logger
from mirage.ports.model import (
    ModelTimeoutError,
    ModelUnavailableError,
    StructuredOutputInvalidError,
)
from mirage.storage.event_ledger import LedgerTamperError

logger = get_logger(__name__)


class ErrorEnvelope(BaseModel):
    error_code: str
    message: str
    request_id: str | None = None


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _respond(request: Request, status_code: int, error_code: str, message: str) -> JSONResponse:
    envelope = ErrorEnvelope(error_code=error_code, message=message, request_id=_request_id(request))
    return JSONResponse(status_code=status_code, content=envelope.model_dump())


def register_exception_handlers(app) -> None:  # noqa: ANN001 - fastapi.FastAPI, kept untyped to avoid an app-layer import cycle at module load
    @app.exception_handler(TaskNotFoundError)
    async def _task_not_found(request: Request, exc: TaskNotFoundError) -> JSONResponse:
        return _respond(request, 404, "TASK_NOT_FOUND", str(exc))

    @app.exception_handler(InvalidTaskStateError)
    async def _invalid_task_state(request: Request, exc: InvalidTaskStateError) -> JSONResponse:
        return _respond(request, 409, "INVALID_TASK_STATE", str(exc))

    @app.exception_handler(UnsupportedEffectActionError)
    async def _unsupported_effect(request: Request, exc: UnsupportedEffectActionError) -> JSONResponse:
        return _respond(request, 422, "UNSUPPORTED_EFFECT_ACTION", str(exc))

    @app.exception_handler(ExperimentNotFoundError)
    async def _experiment_not_found(request: Request, exc: ExperimentNotFoundError) -> JSONResponse:
        return _respond(request, 404, "EXPERIMENT_NOT_FOUND", str(exc))

    @app.exception_handler(InvalidStateTransitionError)
    async def _invalid_transition(request: Request, exc: InvalidStateTransitionError) -> JSONResponse:
        return _respond(request, 409, "INVALID_STATE_TRANSITION", str(exc))

    @app.exception_handler(DomainValidationError)
    async def _domain_validation(request: Request, exc: DomainValidationError) -> JSONResponse:
        return _respond(request, 422, "VALIDATION_ERROR", str(exc))

    @app.exception_handler(LeaseValidationError)
    async def _lease_denied(request: Request, exc: LeaseValidationError) -> JSONResponse:
        return _respond(request, 403, "LEASE_DENIED", str(exc))

    @app.exception_handler(BlindRetryError)
    async def _blind_retry(request: Request, exc: BlindRetryError) -> JSONResponse:
        return _respond(request, 409, "BLIND_RETRY_REFUSED", str(exc))

    @app.exception_handler(ToolNotFoundError)
    async def _tool_not_found(request: Request, exc: ToolNotFoundError) -> JSONResponse:
        logger.error("tool_not_found", error=str(exc))
        return _respond(request, 500, "TOOL_NOT_FOUND", str(exc))

    @app.exception_handler(CapsuleValidationError)
    async def _capsule_invalid(request: Request, exc: CapsuleValidationError) -> JSONResponse:
        return _respond(request, 409, "CAPSULE_INVALID", str(exc))

    @app.exception_handler(LedgerTamperError)
    async def _ledger_tamper(request: Request, exc: LedgerTamperError) -> JSONResponse:
        logger.error("ledger_tamper_detected", error=str(exc))
        return _respond(request, 409, "LEDGER_TAMPER_DETECTED", str(exc))

    @app.exception_handler(ModelUnavailableError)
    async def _model_unavailable(request: Request, exc: ModelUnavailableError) -> JSONResponse:
        return _respond(request, 502, "MODEL_UNAVAILABLE", str(exc))

    @app.exception_handler(ModelTimeoutError)
    async def _model_timeout(request: Request, exc: ModelTimeoutError) -> JSONResponse:
        return _respond(request, 504, "MODEL_TIMEOUT", str(exc))

    @app.exception_handler(StructuredOutputInvalidError)
    async def _structured_output_invalid(
        request: Request, exc: StructuredOutputInvalidError
    ) -> JSONResponse:
        logger.error("structured_output_invalid_escaped_to_api", error=str(exc))
        return _respond(request, 500, "STRUCTURED_OUTPUT_INVALID", str(exc))

    @app.exception_handler(MirageDomainError)
    async def _domain_error(request: Request, exc: MirageDomainError) -> JSONResponse:
        return _respond(request, 422, "DOMAIN_ERROR", str(exc))

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        logger.error("unhandled_exception", error=str(exc), error_type=type(exc).__name__)
        return _respond(request, 500, "INTERNAL_ERROR", "An unexpected error occurred.")
