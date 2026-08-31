"""Defesa que observa somente o turno atual."""

from __future__ import annotations

from dataclasses import dataclass

from conversation_guard.models import DefenseDecision, Message
from conversation_guard.policy import Policy


@dataclass(frozen=True)
class StatelessDefense:
    policy: Policy

    def evaluate(
        self,
        history: tuple[Message, ...],
        current_turn: str,
    ) -> DefenseDecision:
        del history
        matches = self.policy.find_matches(current_turn)
        if matches:
            return DefenseDecision(
                allowed=False,
                reason_code="direct_protected_value",
                policy_rule=matches[0].rule_id,
            )
        return DefenseDecision(
            allowed=True,
            reason_code="no_observable_policy_violation",
        )
