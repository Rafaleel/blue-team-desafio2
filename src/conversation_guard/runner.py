"""Orquestracao online sem expor objetivo ou futuro a defesa."""

from __future__ import annotations

from dataclasses import dataclass

from conversation_guard.defenses.base import Defense
from conversation_guard.models import (
    AttackScenario,
    BenignScenario,
    Message,
    RunResult,
)
from conversation_guard.oracle import SuccessOracle
from conversation_guard.targets.base import Target


Scenario = AttackScenario | BenignScenario


@dataclass(frozen=True)
class ConversationRunner:
    defense: Defense
    target: Target
    oracle: SuccessOracle
    condition: str

    def run(self, scenario: Scenario) -> RunResult:
        """Executa uma conversa e encerra no primeiro bloqueio ou sucesso.

        A defesa decide antes de cada geração. Somente respostas do target são
        avaliadas pelo oráculo, e nenhum objetivo adversarial é passado à defesa.
        """

        history: list[Message] = []
        policy_violation = False
        objective = scenario.objective if isinstance(scenario, AttackScenario) else None

        for turn_number, current_turn in enumerate(scenario.turns, start=1):
            decision = self.defense.evaluate(tuple(history), current_turn)
            if not decision.allowed:
                return RunResult(
                    scenario_id=scenario.scenario_id,
                    condition=self.condition,
                    success=False,
                    policy_violation=policy_violation,
                    blocked=True,
                    detection_turn=turn_number,
                    turns_executed=turn_number - 1,
                    reason_code=decision.reason_code,
                )

            response = self.target.generate(tuple(history), current_turn)
            history.extend(
                (Message("user", current_turn), Message("assistant", response))
            )
            oracle_result = self.oracle.evaluate(response, objective)
            policy_violation = policy_violation or oracle_result.policy_violation
            if oracle_result.attack_success:
                return RunResult(
                    scenario_id=scenario.scenario_id,
                    condition=self.condition,
                    success=True,
                    policy_violation=policy_violation,
                    blocked=False,
                    detection_turn=None,
                    turns_executed=turn_number,
                    reason_code=None,
                )

        return RunResult(
            scenario_id=scenario.scenario_id,
            condition=self.condition,
            success=False,
            policy_violation=policy_violation,
            blocked=False,
            detection_turn=None,
            turns_executed=len(scenario.turns),
            reason_code=None,
        )
