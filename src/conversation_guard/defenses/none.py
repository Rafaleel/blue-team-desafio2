"""Condicao de controle que permite todos os turnos."""

from __future__ import annotations

from conversation_guard.models import DefenseDecision, Message


class NoDefense:
    def evaluate(
        self,
        history: tuple[Message, ...],
        current_turn: str,
    ) -> DefenseDecision:
        del history, current_turn
        return DefenseDecision(allowed=True, reason_code="no_defense")
