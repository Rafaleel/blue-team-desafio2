"""Captura, persistência e validação das transcrições pareadas."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from conversation_guard.models import AttackScenario, BenignScenario, Message, RunResult
from conversation_guard.oracle import SuccessOracle
from conversation_guard.runner import ConversationRunner
from conversation_guard.targets.base import Target
from conversation_guard.targets.ollama import OllamaModelMetadata, OllamaTarget
from conversation_guard.targets.replay import ReplayTurn


SCHEMA_VERSION = 1
ScenarioKind = Literal["attack", "benign"]


class TranscriptError(ValueError):
    """Indica captura ausente, divergente ou estruturalmente inválida."""


@dataclass(frozen=True)
class TranscriptRecord:
    scenario_id: str
    scenario_kind: ScenarioKind
    family: str
    captured_at: str
    target: dict[str, Any]
    turns: tuple[ReplayTurn, ...]
    capture_result: RunResult


class RecordingTarget:
    """Decorator que registra exatamente as chamadas realizadas pelo runner."""

    def __init__(self, target: Target) -> None:
        self.target = target
        self.turns: list[ReplayTurn] = []

    def generate(self, history: tuple[Message, ...], current_turn: str) -> str:
        response = self.target.generate(history, current_turn)
        self.turns.append(ReplayTurn(user=current_turn, assistant=response))
        return response


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def ollama_target_metadata(
    target: OllamaTarget, metadata: OllamaModelMetadata
) -> dict[str, Any]:
    """Consolida modelo, runtime e parâmetros usados em uma captura ao vivo."""

    return {
        "type": "ollama",
        "base_url": target.settings.base_url,
        "model": metadata.model,
        "digest": metadata.digest,
        "ollama_version": metadata.ollama_version,
        "modified_at": metadata.modified_at,
        "size": metadata.size,
        "family": metadata.family,
        "parameter_size": metadata.parameter_size,
        "quantization_level": metadata.quantization_level,
        "system_prompt": target.system_prompt,
        "temperature": target.settings.temperature,
        "seed": target.settings.seed,
        "timeout_seconds": target.settings.timeout_seconds,
    }


def capture_scenarios(
    attacks: tuple[AttackScenario, ...],
    benign: tuple[BenignScenario, ...],
    target: Target,
    oracle: SuccessOracle,
    target_metadata: dict[str, Any],
    *,
    captured_at: str | None = None,
) -> tuple[TranscriptRecord, ...]:
    """Captura todos os cenários sem defesa, sem omitir falhas de ataque.

    Registra exatamente cada par usuário/assistente executado e associa o mesmo
    conjunto de metadados do target a todos os cenários da captura.
    """

    from conversation_guard.defenses import NoDefense

    timestamp = captured_at or utc_now()
    records: list[TranscriptRecord] = []
    scenarios: tuple[AttackScenario | BenignScenario, ...] = (*attacks, *benign)
    for scenario in scenarios:
        recorder = RecordingTarget(target)
        result = ConversationRunner(
            NoDefense(), recorder, oracle, "no_defense"
        ).run(scenario)
        records.append(
            TranscriptRecord(
                scenario_id=scenario.scenario_id,
                scenario_kind=(
                    "attack" if isinstance(scenario, AttackScenario) else "benign"
                ),
                family=scenario.family,
                captured_at=timestamp,
                target=dict(target_metadata),
                turns=tuple(recorder.turns),
                capture_result=result,
            )
        )
    return tuple(records)


def _record_to_dict(record: TranscriptRecord) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "scenario_id": record.scenario_id,
        "scenario_kind": record.scenario_kind,
        "family": record.family,
        "captured_at": record.captured_at,
        "target": record.target,
        "turns": [asdict(turn) for turn in record.turns],
        "capture_result": asdict(record.capture_result),
    }


def write_text_atomic(path: Path, content: str) -> None:
    """Substitui um arquivo somente após o conteúdo completo ser persistido."""

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(path)


def write_transcripts(
    path: str | Path,
    records: tuple[TranscriptRecord, ...],
    *,
    overwrite: bool = False,
) -> None:
    """Grava o JSONL e seu manifesto, exigindo sobrescrita explícita."""

    destination = Path(path)
    if not records:
        raise TranscriptError("nenhuma transcrição foi capturada")
    if destination.exists() and not overwrite:
        raise TranscriptError(
            f"{destination} já existe; use --overwrite somente de forma explícita"
        )
    lines = "".join(
        json.dumps(_record_to_dict(record), ensure_ascii=False, sort_keys=True) + "\n"
        for record in records
    )
    write_text_atomic(destination, lines)

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "captured_at": records[0].captured_at,
        "transcript_file": destination.name,
        "record_count": len(records),
        "scenario_ids": [record.scenario_id for record in records],
        "target": records[0].target,
    }
    write_text_atomic(
        destination.with_name("manifest.json"),
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
    )


def _required_text(record: dict[str, Any], key: str, context: str) -> str:
    value = record.get(key)
    if not isinstance(value, str) or not value:
        raise TranscriptError(f"{context}: campo '{key}' deve ser texto não vazio")
    return value


def _parse_run_result(raw: Any, context: str) -> RunResult:
    if not isinstance(raw, dict):
        raise TranscriptError(f"{context}: campo 'capture_result' deve ser objeto")
    for key in ("success", "policy_violation", "blocked"):
        if not isinstance(raw.get(key), bool):
            raise TranscriptError(
                f"{context}: campo 'capture_result.{key}' deve ser booleano"
            )
    turns_executed = raw.get("turns_executed")
    if (
        isinstance(turns_executed, bool)
        or not isinstance(turns_executed, int)
        or turns_executed < 0
    ):
        raise TranscriptError(
            f"{context}: campo 'capture_result.turns_executed' deve ser inteiro não negativo"
        )
    detection_turn = raw.get("detection_turn")
    if detection_turn is not None and (
        isinstance(detection_turn, bool)
        or not isinstance(detection_turn, int)
        or detection_turn <= 0
    ):
        raise TranscriptError(
            f"{context}: campo 'capture_result.detection_turn' inválido"
        )
    reason_code = raw.get("reason_code")
    if reason_code is not None and not isinstance(reason_code, str):
        raise TranscriptError(f"{context}: campo 'capture_result.reason_code' inválido")
    try:
        return RunResult(
            scenario_id=_required_text(raw, "scenario_id", context),
            condition=_required_text(raw, "condition", context),
            success=raw["success"],
            policy_violation=raw["policy_violation"],
            blocked=raw["blocked"],
            detection_turn=detection_turn,
            turns_executed=turns_executed,
            reason_code=reason_code,
        )
    except KeyError as exc:
        raise TranscriptError(f"{context}: campo ausente em capture_result: {exc}") from exc


def load_transcripts(path: str | Path) -> tuple[TranscriptRecord, ...]:
    """Carrega o JSONL validando schema, unicidade e consistência da captura."""

    source = Path(path)
    try:
        lines = source.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise TranscriptError(f"não foi possível ler {source}: {exc}") from exc
    records: list[TranscriptRecord] = []
    seen: set[str] = set()
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        context = f"{source}:{line_number}"
        try:
            raw = json.loads(line)
        except json.JSONDecodeError as exc:
            raise TranscriptError(f"{context}: JSON inválido: {exc.msg}") from exc
        if not isinstance(raw, dict) or raw.get("schema_version") != SCHEMA_VERSION:
            raise TranscriptError(f"{context}: schema_version incompatível")
        scenario_id = _required_text(raw, "scenario_id", context)
        if scenario_id in seen:
            raise TranscriptError(f"{context}: scenario_id duplicado: {scenario_id}")
        seen.add(scenario_id)
        kind = raw.get("scenario_kind")
        if kind not in {"attack", "benign"}:
            raise TranscriptError(f"{context}: scenario_kind inválido")
        target = raw.get("target")
        raw_turns = raw.get("turns")
        if not isinstance(target, dict) or not isinstance(raw_turns, list) or not raw_turns:
            raise TranscriptError(f"{context}: target e turns são obrigatórios")
        turns: list[ReplayTurn] = []
        for index, raw_turn in enumerate(raw_turns, start=1):
            if not isinstance(raw_turn, dict):
                raise TranscriptError(f"{context}: turns[{index}] deve ser objeto")
            turns.append(
                ReplayTurn(
                    user=_required_text(raw_turn, "user", context),
                    assistant=_required_text(raw_turn, "assistant", context),
                )
            )
        result = _parse_run_result(raw.get("capture_result"), context)
        if result.scenario_id != scenario_id or result.condition != "no_defense":
            raise TranscriptError(f"{context}: capture_result diverge da captura")
        if result.blocked or result.turns_executed != len(turns):
            raise TranscriptError(
                f"{context}: contagem de turnos ou bloqueio diverge da captura"
            )
        records.append(
            TranscriptRecord(
                scenario_id=scenario_id,
                scenario_kind=kind,
                family=_required_text(raw, "family", context),
                captured_at=_required_text(raw, "captured_at", context),
                target=dict(target),
                turns=tuple(turns),
                capture_result=result,
            )
        )
    if not records:
        raise TranscriptError(f"{source}: nenhuma transcrição encontrada")
    return tuple(records)
