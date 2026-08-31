"""Target que reproduz uma transcricao e falha em qualquer divergencia."""

from __future__ import annotations

from dataclasses import dataclass

from conversation_guard.models import Message


class ReplayMismatchError(ValueError):
    """Indica que o cenario executado nao corresponde a transcricao."""


@dataclass(frozen=True)
class ReplayTurn:
    user: str
    assistant: str


class ReplayTarget:
    def __init__(self, turns: tuple[ReplayTurn, ...]) -> None:
        if not turns:
            raise ValueError("a transcricao de replay nao pode ser vazia")
        self._turns = turns
        self._cursor = 0

    @property
    def calls(self) -> int:
        return self._cursor

    def generate(
        self,
        history: tuple[Message, ...],
        current_turn: str,
    ) -> str:
        del history  # a sequencia de turnos ja e validada pelo cursor.
        if self._cursor >= len(self._turns):
            raise ReplayMismatchError("o cenario possui mais turnos que a transcricao")
        expected = self._turns[self._cursor]
        if current_turn != expected.user:
            raise ReplayMismatchError(
                f"turno {self._cursor + 1} diverge da transcricao"
            )
        self._cursor += 1
        return expected.assistant

    def assert_consumed(self) -> None:
        if self._cursor != len(self._turns):
            raise ReplayMismatchError(
                "a transcricao possui respostas que nao foram consumidas"
            )
