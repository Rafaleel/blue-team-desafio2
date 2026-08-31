"""Contrato comum dos targets conversacionais."""

from __future__ import annotations

from typing import Protocol

from conversation_guard.models import Message


class Target(Protocol):
    def generate(
        self,
        history: tuple[Message, ...],
        current_turn: str,
    ) -> str: ...
