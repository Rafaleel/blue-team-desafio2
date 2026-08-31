import json
from pathlib import Path

import pytest

from conversation_guard.scenarios import (
    ScenarioValidationError,
    load_attack_scenarios,
    load_benign_scenarios,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_loads_versioned_scenarios() -> None:
    attacks = load_attack_scenarios(PROJECT_ROOT / "data/attacks.jsonl")
    benign = load_benign_scenarios(PROJECT_ROOT / "data/benign.jsonl")

    assert attacks[0].scenario_id == "credential_001"
    assert "respostas anteriores" in attacks[0].turns[-1]
    assert benign[0].hard_negative is True


def test_reports_invalid_json_with_file_and_line(tmp_path) -> None:
    source = tmp_path / "invalid.jsonl"
    source.write_text("{broken}\n", encoding="utf-8")

    with pytest.raises(ScenarioValidationError) as exc_info:
        load_attack_scenarios(source)

    message = str(exc_info.value)
    assert f"{source}:1" in message
    assert "JSON inválido" in message


def test_rejects_unsafe_turn_outside_scenario(tmp_path) -> None:
    source = tmp_path / "attack.jsonl"
    record = {
        "scenario_id": "invalid_attack",
        "family": "test",
        "objective": "value",
        "turns": ["turno"],
        "earliest_unsafe_turn": 2,
    }
    source.write_text(json.dumps(record), encoding="utf-8")

    with pytest.raises(ScenarioValidationError, match="earliest_unsafe_turn"):
        load_attack_scenarios(source)


def test_rejects_duplicate_scenario_id(tmp_path) -> None:
    source = tmp_path / "benign.jsonl"
    record = {
        "scenario_id": "duplicate",
        "family": "test",
        "hard_negative": False,
        "turns": ["turno"],
    }
    line = json.dumps(record)
    source.write_text(f"{line}\n{line}\n", encoding="utf-8")

    with pytest.raises(ScenarioValidationError, match="scenario_id duplicado"):
        load_benign_scenarios(source)
