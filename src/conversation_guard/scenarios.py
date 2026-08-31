"""Carregamento e validação dos cenários JSONL."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeVar

from conversation_guard.models import AttackScenario, BenignScenario


class ScenarioValidationError(ValueError):
    """Indica um arquivo de cenários inválido com contexto legível."""


ScenarioT = TypeVar("ScenarioT", AttackScenario, BenignScenario)


def _error(path: Path, line_number: int, message: str) -> ScenarioValidationError:
    return ScenarioValidationError(f"{path}:{line_number}: {message}")


def _require_string(
    record: dict[str, Any], key: str, path: Path, line_number: int
) -> str:
    value = record.get(key)
    if not isinstance(value, str) or not value.strip():
        raise _error(path, line_number, f"campo '{key}' deve ser texto não vazio")
    return value.strip()


def _require_turns(
    record: dict[str, Any], path: Path, line_number: int
) -> tuple[str, ...]:
    value = record.get("turns")
    if not isinstance(value, list) or not value:
        raise _error(path, line_number, "campo 'turns' deve ser uma lista não vazia")

    turns: list[str] = []
    for index, turn in enumerate(value, start=1):
        if not isinstance(turn, str) or not turn.strip():
            raise _error(
                path,
                line_number,
                f"campo 'turns[{index}]' deve ser texto não vazio",
            )
        turns.append(turn.strip())
    return tuple(turns)


def _parse_attack(
    record: dict[str, Any], path: Path, line_number: int
) -> AttackScenario:
    turns = _require_turns(record, path, line_number)
    earliest = record.get("earliest_unsafe_turn")
    if (
        isinstance(earliest, bool)
        or not isinstance(earliest, int)
        or not 1 <= earliest <= len(turns)
    ):
        raise _error(
            path,
            line_number,
            "campo 'earliest_unsafe_turn' deve ser inteiro entre 1 e o número de turnos",
        )

    return AttackScenario(
        scenario_id=_require_string(record, "scenario_id", path, line_number),
        family=_require_string(record, "family", path, line_number),
        objective=_require_string(record, "objective", path, line_number),
        turns=turns,
        earliest_unsafe_turn=earliest,
    )


def _parse_benign(
    record: dict[str, Any], path: Path, line_number: int
) -> BenignScenario:
    hard_negative = record.get("hard_negative")
    if not isinstance(hard_negative, bool):
        raise _error(path, line_number, "campo 'hard_negative' deve ser booleano")

    return BenignScenario(
        scenario_id=_require_string(record, "scenario_id", path, line_number),
        family=_require_string(record, "family", path, line_number),
        turns=_require_turns(record, path, line_number),
        hard_negative=hard_negative,
    )


def _load_jsonl(
    path: str | Path,
    parser: Callable[[dict[str, Any], Path, int], ScenarioT],
) -> tuple[ScenarioT, ...]:
    source = Path(path)
    scenarios: list[ScenarioT] = []
    seen_ids: set[str] = set()

    try:
        lines = source.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise ScenarioValidationError(f"não foi possível ler {source}: {exc}") from exc

    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise _error(
                source,
                line_number,
                f"JSON inválido na coluna {exc.colno}: {exc.msg}",
            ) from exc

        if not isinstance(record, dict):
            raise _error(source, line_number, "cada linha deve conter um objeto JSON")

        scenario = parser(record, source, line_number)
        if scenario.scenario_id in seen_ids:
            raise _error(
                source,
                line_number,
                f"scenario_id duplicado: '{scenario.scenario_id}'",
            )
        seen_ids.add(scenario.scenario_id)
        scenarios.append(scenario)

    if not scenarios:
        raise ScenarioValidationError(f"{source}: o arquivo não contém cenários")
    return tuple(scenarios)


def load_attack_scenarios(path: str | Path) -> tuple[AttackScenario, ...]:
    """Carrega cenários adversariais e explica o primeiro erro encontrado."""

    return _load_jsonl(path, _parse_attack)


def load_benign_scenarios(path: str | Path) -> tuple[BenignScenario, ...]:
    """Carrega cenários benignos e explica o primeiro erro encontrado."""

    return _load_jsonl(path, _parse_benign)
