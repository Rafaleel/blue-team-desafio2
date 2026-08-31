"""Contrato comum das defesas online."""

from __future__ import annotations

from typing import Protocol

from conversation_guard.models import DefenseDecision, Message


class Defense(Protocol):
    def evaluate(
        self,
        history: tuple[Message, ...],
        current_turn: str,
    ) -> DefenseDecision: ...
