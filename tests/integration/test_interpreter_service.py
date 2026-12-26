import pytest

from mirage.application.contact_directory import ContactDirectory
from mirage.application.interpreter_service import InterpretationAbstainedError, InterpreterService
from mirage.domain.enums import RiskLevel
from mirage.models.mock_model import MockModelAdapter
from mirage.models.schemas import (
    EntityType,
    InterpretedEntity,
    RequestInterpretation,
    RequestType,
    ResolutionStatus,
    Subgoal,
    SubgoalType,
)


def _contacts() -> ContactDirectory:
    return ContactDirectory.from_json_file()


async def test_interpret_resolves_known_contact_and_overrides_model_guess() -> None:
    model = MockModelAdapter()
    model.queue_structured(
        RequestInterpretation(
            request_type=RequestType.MULTI_STEP_TASK,
            objective="Prepare and send a report",
            subgoals=[
                Subgoal(id="goal_1", type=SubgoalType.SEND_EXTERNAL_MESSAGE, description="Send to Ahmad")
            ],
            entities=[
                InterpretedEntity(
                    type=EntityType.PERSON,
                    value="Ahmad",
                    resolved_value="wrong@example.test",
                    resolution_status=ResolutionStatus.AMBIGUOUS,
                )
            ],
            required_tools=["mock_email.send"],
            risk_level=RiskLevel.HIGH,
        )
    )
    service = InterpreterService(model, _contacts())
    result = await service.interpret("Send the report to Ahmad")

    entity = result.interpretation.entities[0]
    assert entity.resolved_value == "ahmed@example.test"
    assert entity.resolution_status == ResolutionStatus.RESOLVED
    assert result.original_message == "Send the report to Ahmad"


async def test_interpret_marks_unknown_person_unresolved_even_if_model_claims_resolved() -> None:
    model = MockModelAdapter()
    model.queue_structured(
        RequestInterpretation(
            request_type=RequestType.MULTI_STEP_TASK,
            objective="Send to someone unknown",
            entities=[
                InterpretedEntity(
                    type=EntityType.PERSON,
                    value="Nobody Known",
                    resolved_value="fabricated@example.test",
                    resolution_status=ResolutionStatus.RESOLVED,
                )
            ],
            risk_level=RiskLevel.HIGH,
        )
    )
    service = InterpreterService(model, _contacts())
    result = await service.interpret("send it to nobody known")

    entity = result.interpretation.entities[0]
    assert entity.resolution_status == ResolutionStatus.UNRESOLVED
    assert entity.resolved_value is None


async def test_interpret_abstains_after_exhausting_retries() -> None:
    model = MockModelAdapter()
    model.queue_invalid_structured_text("not json")
    model.queue_invalid_structured_text("still not json")
    model.queue_invalid_structured_text("nope")
    service = InterpreterService(model, ContactDirectory.empty())
    with pytest.raises(InterpretationAbstainedError):
        await service.interpret("do something")


async def test_interpret_preserves_original_and_normalized_text_separately() -> None:
    model = MockModelAdapter()
    model.queue_structured(
        RequestInterpretation(
            request_type=RequestType.SINGLE_STEP_TASK, objective="x", risk_level=RiskLevel.LOW
        )
    )
    service = InterpreterService(model, ContactDirectory.empty())
    result = await service.interpret("  hi there  ")
    assert result.original_message == "  hi there  "
    assert result.normalized_message == "hi there"
