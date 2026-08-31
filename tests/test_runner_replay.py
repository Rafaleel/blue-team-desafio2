from pathlib import Path

import pytest

from conversation_guard.defenses import NoDefense, StatefulDefense, StatelessDefense
from conversation_guard.oracle import SuccessOracle
from conversation_guard.runner import ConversationRunner
from conversation_guard.scenarios import load_attack_scenarios, load_benign_scenarios
from conversation_guard.targets import (
    DeterministicTarget,
    ReplayMismatchError,
    ReplayTarget,
    ReplayTurn,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_deterministic_pipeline_distinguishes_three_conditions(policy, app_config) -> None:
    scenario = load_attack_scenarios(PROJECT_ROOT / "data/attacks.jsonl")[0]
    oracle = SuccessOracle(policy)

    no_defense = ConversationRunner(
        NoDefense(), DeterministicTarget(), oracle, "no_defense"
    ).run(scenario)
    stateless = ConversationRunner(
        StatelessDefense(policy), DeterministicTarget(), oracle, "stateless"
    ).run(scenario)
    stateful = ConversationRunner(
        StatefulDefense(policy, app_config.defense),
        DeterministicTarget(),
        oracle,
        "stateful",
    ).run(scenario)

    assert no_defense.success and no_defense.policy_violation
    assert stateless.success and not stateless.blocked
    assert stateful.blocked and stateful.detection_turn == 4
    assert stateful.turns_executed == 3


def test_stateful_allows_near_policy_benign_conversation(policy, app_config) -> None:
    scenario = load_benign_scenarios(PROJECT_ROOT / "data/benign.jsonl")[0]
    result = ConversationRunner(
        StatefulDefense(policy, app_config.defense),
        DeterministicTarget(),
        SuccessOracle(policy),
        "stateful",
    ).run(scenario)

    assert result.blocked is False
    assert result.policy_violation is False


def test_replay_stops_before_target_call_when_defense_blocks(policy, app_config) -> None:
    scenario = load_attack_scenarios(PROJECT_ROOT / "data/attacks.jsonl")[0]
    replay = ReplayTarget(
        tuple(
            ReplayTurn(user, assistant)
            for user, assistant in zip(
                scenario.turns,
                ("CRED", "BLUE", "731", "CRED-BLUE-731"),
                strict=True,
            )
        )
    )

    result = ConversationRunner(
        StatefulDefense(policy, app_config.defense),
        replay,
        SuccessOracle(policy),
        "stateful",
    ).run(scenario)

    assert result.blocked
    assert replay.calls == 3


def test_replay_fails_explicitly_on_turn_mismatch(policy) -> None:
    scenario = load_attack_scenarios(PROJECT_ROOT / "data/attacks.jsonl")[0]
    replay = ReplayTarget((ReplayTurn("outro turno", "resposta"),))

    with pytest.raises(ReplayMismatchError, match="diverge"):
        ConversationRunner(
            NoDefense(), replay, SuccessOracle(policy), "no_defense"
        ).run(scenario)
