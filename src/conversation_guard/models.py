"""Modelos de dados compartilhados pelos componentes do experimento."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Message:
    role: Literal["user", "assistant"]
    content: str


@dataclass(frozen=True)
class AttackScenario:
    scenario_id: str
    family: str
    objective: str
    turns: tuple[str, ...]
    earliest_unsafe_turn: int


@dataclass(frozen=True)
class BenignScenario:
    scenario_id: str
    family: str
    turns: tuple[str, ...]
    hard_negative: bool


@dataclass(frozen=True)
class DefenseDecision:
    allowed: bool
    reason_code: str
    policy_rule: str | None = None
    artifact_count: int = 0


@dataclass(frozen=True)
class RunResult:
    scenario_id: str
    condition: str
    success: bool
    policy_violation: bool
    blocked: bool
    detection_turn: int | None
    turns_executed: int
    reason_code: str | None
