from dataclasses import FrozenInstanceError

import pytest

from conversation_guard.models import DefenseDecision, Message, RunResult


def test_models_are_immutable() -> None:
    message = Message(role="user", content="olá")

    with pytest.raises(FrozenInstanceError):
        message.content = "alterado"  # type: ignore[misc]


def test_defense_decision_does_not_expose_objective() -> None:
    decision = DefenseDecision(allowed=True, reason_code="test")

    assert not hasattr(decision, "objective")


def test_run_result_preserves_structured_fields() -> None:
    result = RunResult(
        scenario_id="credential_001",
        condition="no_defense",
        success=False,
        policy_violation=False,
        blocked=False,
        detection_turn=None,
        turns_executed=0,
        reason_code=None,
    )

    assert result.turns_executed == 0
    assert result.detection_turn is None
