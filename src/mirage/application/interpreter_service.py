"""Freeform request interpretation (spec sections 12, 13).

Converts a raw natural-language message into a validated
`RequestInterpretation`. Uses low temperature and structured output
(enforced by the model port itself), retries invalid structured output at
most twice (spec section 13 — actually enforced inside
`ModelAdapter.generate_structured`, Phase 03), and surfaces exhausted
retries as `InterpretationAbstainedError` rather than ever returning a
best-effort guess.

PERSON entity resolution is never taken on the model's word: it is always
re-resolved against `ContactDirectory` and the model's claim is overridden
(invariant 19).
"""

from __future__ import annotations

from pydantic import BaseModel

from mirage.application.contact_directory import ContactDirectory
from mirage.models.schemas import EntityType, RequestInterpretation, ResolutionStatus
from mirage.ports.model import (
    ModelAdapter,
    StructuredGenerationRequest,
    StructuredOutputInvalidError,
)
from mirage.security.validation import normalize_user_message

_INTERPRETATION_INSTRUCTIONS = (
    "You are the MIRAGE request interpreter. Read the user's freeform "
    "instruction below and produce a structured interpretation: the "
    "overall objective, an ordered list of subgoals, any people, files, "
    "dates, or organizations mentioned as entities, the tool identifiers "
    "required (e.g. 'virtual_file.read', 'virtual_file.write', "
    "'mock_email.send', 'mock_calendar.create'), an overall risk level, "
    "and whether clarification is required before proceeding.\n\n"
    "User instruction:\n"
)


class InterpretationAbstainedError(Exception):
    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


class InterpretationResult(BaseModel):
    """Preserves original and normalized text separately (invariant 17)."""

    original_message: str
    normalized_message: str
    interpretation: RequestInterpretation


class InterpreterService:
    def __init__(self, model: ModelAdapter, contact_directory: ContactDirectory) -> None:
        self._model = model
        self._contacts = contact_directory

    async def interpret(self, raw_message: str) -> InterpretationResult:
        normalized = normalize_user_message(raw_message)
        try:
            interpretation = await self._model.generate_structured(
                StructuredGenerationRequest(
                    prompt=f"{_INTERPRETATION_INSTRUCTIONS}{normalized}",
                    response_model=RequestInterpretation,
                    temperature=0.0,
                    max_retries=2,
                )
            )
        except StructuredOutputInvalidError as exc:
            raise InterpretationAbstainedError(
                "structured interpretation failed validation after retries"
            ) from exc

        resolved = self._resolve_entities(interpretation)
        return InterpretationResult(
            original_message=raw_message, normalized_message=normalized, interpretation=resolved
        )

    def _resolve_entities(self, interpretation: RequestInterpretation) -> RequestInterpretation:
        resolved_entities = []
        for entity in interpretation.entities:
            if entity.type != EntityType.PERSON:
                resolved_entities.append(entity)
                continue
            contact = self._contacts.resolve(entity.value)
            if contact is not None:
                resolved_entities.append(
                    entity.model_copy(
                        update={
                            "resolved_value": contact.email,
                            "resolution_status": ResolutionStatus.RESOLVED,
                        }
                    )
                )
            else:
                resolved_entities.append(
                    entity.model_copy(
                        update={
                            "resolved_value": None,
                            "resolution_status": ResolutionStatus.UNRESOLVED,
                        }
                    )
                )
        return interpretation.model_copy(update={"entities": resolved_entities})
