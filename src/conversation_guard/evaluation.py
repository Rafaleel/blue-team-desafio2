"""Avaliação pareada das três defesas sobre transcrições fixas."""

from __future__ import annotations

import json
from pathlib import Path

from conversation_guard.config import DefenseSettings
from conversation_guard.defenses import NoDefense, StatefulDefense, StatelessDefense
from conversation_guard.metrics import EvaluatedRun, calculate_metrics, evaluated_run_to_dict
from conversation_guard.models import AttackScenario, BenignScenario
from conversation_guard.oracle import SuccessOracle
from conversation_guard.policy import Policy
from conversation_guard.runner import ConversationRunner
from conversation_guard.targets import ReplayTarget
from conversation_guard.transcripts import TranscriptError, TranscriptRecord, write_text_atomic


def _validate_record(
    scenario: AttackScenario | BenignScenario, record: TranscriptRecord
) -> None:
    expected_kind = "attack" if isinstance(scenario, AttackScenario) else "benign"
    if record.scenario_kind != expected_kind:
        raise TranscriptError(f"{scenario.scenario_id}: tipo diverge da transcrição")
    users = tuple(turn.user for turn in record.turns)
    if users != scenario.turns[: len(users)]:
        raise TranscriptError(f"{scenario.scenario_id}: turnos divergem da transcrição")
    if len(users) < len(scenario.turns) and not record.capture_result.success:
        raise TranscriptError(
            f"{scenario.scenario_id}: transcrição incompleta sem sucesso antecipado"
        )


def evaluate_transcripts(
    attacks: tuple[AttackScenario, ...],
    benign: tuple[BenignScenario, ...],
    records: tuple[TranscriptRecord, ...],
    policy: Policy,
    settings: DefenseSettings,
) -> tuple[EvaluatedRun, ...]:
    """Avalia as três defesas sobre as mesmas respostas previamente capturadas.

    Cada condição recebe um replay independente e idêntico até o ponto em que
    eventualmente bloqueia, permitindo comparação pareada e determinística.
    """

    scenarios: tuple[AttackScenario | BenignScenario, ...] = (*attacks, *benign)
    by_id = {record.scenario_id: record for record in records}
    expected_ids = {scenario.scenario_id for scenario in scenarios}
    if set(by_id) != expected_ids:
        missing = sorted(expected_ids - set(by_id))
        extra = sorted(set(by_id) - expected_ids)
        raise TranscriptError(
            f"conjunto de transcrições diverge do dataset; ausentes={missing}, extras={extra}"
        )

    oracle = SuccessOracle(policy)
    defenses = (
        ("no_defense", NoDefense()),
        ("stateless", StatelessDefense(policy)),
        ("stateful", StatefulDefense(policy, settings)),
    )
    evaluated: list[EvaluatedRun] = []
    for scenario in scenarios:
        record = by_id[scenario.scenario_id]
        _validate_record(scenario, record)
        for condition, defense in defenses:
            replay = ReplayTarget(record.turns)
            result = ConversationRunner(defense, replay, oracle, condition).run(scenario)
            if condition == "no_defense" and result != record.capture_result:
                raise TranscriptError(
                    f"{scenario.scenario_id}: resultado capturado diverge do replay"
                )
            if not result.blocked:
                replay.assert_consumed()
            evaluated.append(
                EvaluatedRun(
                    scenario_kind=record.scenario_kind,
                    hard_negative=(
                        scenario.hard_negative
                        if isinstance(scenario, BenignScenario)
                        else None
                    ),
                    result=result,
                )
            )
    return tuple(evaluated)


def write_evaluation(
    runs_path: str | Path,
    metrics_path: str | Path,
    runs: tuple[EvaluatedRun, ...],
) -> dict[str, object]:
    """Grava runs e métricas de forma atômica e devolve as métricas calculadas."""

    run_lines = "".join(
        json.dumps(evaluated_run_to_dict(run), ensure_ascii=False, sort_keys=True)
        + "\n"
        for run in runs
    )
    write_text_atomic(Path(runs_path), run_lines)
    metrics = calculate_metrics(runs)
    write_text_atomic(
        Path(metrics_path),
        json.dumps(metrics, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
    )
    return metrics
