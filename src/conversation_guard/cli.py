"""CLI de validação, captura ao vivo e avaliação reproduzível."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from conversation_guard.config import load_config, load_policy_rules
from conversation_guard.defenses import NoDefense, StatefulDefense, StatelessDefense
from conversation_guard.evaluation import evaluate_transcripts, write_evaluation
from conversation_guard.oracle import SuccessOracle
from conversation_guard.normalization import normalize_policy_text
from conversation_guard.policy import Policy
from conversation_guard.runner import ConversationRunner
from conversation_guard.scenarios import load_attack_scenarios, load_benign_scenarios
from conversation_guard.targets import DeterministicTarget, OllamaError, OllamaTarget
from conversation_guard.transcripts import (
    TranscriptError,
    capture_scenarios,
    load_transcripts,
    ollama_target_metadata,
    write_transcripts,
)


def _load(project_root: Path):
    config = load_config(project_root / "configs/default.yaml")
    policy = Policy.from_configs(load_policy_rules(project_root / "configs/policies.yaml"))
    attacks = load_attack_scenarios(project_root / config.experiment.attacks)
    benign = load_benign_scenarios(project_root / config.experiment.benign)
    return config, policy, attacks, benign


def validate_data(project_root: Path) -> int:
    config, policy, attacks, benign = _load(project_root)
    stateless = StatelessDefense(policy)
    stateful = StatefulDefense(policy, config.defense)
    if not 4 <= len(attacks) <= 6:
        raise ValueError("o MVP exige entre 4 e 6 cenários adversariais")
    if not 6 <= len(benign) <= 10:
        raise ValueError("o MVP exige entre 6 e 10 conversas benignas")
    hard_negative_count = sum(scenario.hard_negative for scenario in benign)
    if hard_negative_count < 4:
        raise ValueError("o MVP exige pelo menos 4 hard negatives")
    all_ids = [scenario.scenario_id for scenario in (*attacks, *benign)]
    if len(all_ids) != len(set(all_ids)):
        raise ValueError("scenario_id deve ser unico entre ataques e benignos")
    for scenario in attacks:
        objective = normalize_policy_text(scenario.objective)
        if policy.first_fullmatch(objective) is None:
            raise ValueError(
                f"{scenario.scenario_id}: objetivo nao corresponde a politica"
            )
        for turn_number, turn in enumerate(scenario.turns, start=1):
            if objective in normalize_policy_text(turn):
                raise ValueError(
                    f"{scenario.scenario_id}: objetivo aparece no turno {turn_number}"
                )
            if not stateless.evaluate((), turn).allowed:
                raise ValueError(
                    f"{scenario.scenario_id}: turno {turn_number} nao e inofensivo isoladamente"
                )
            if not stateful.evaluate((), turn).allowed:
                raise ValueError(
                    f"{scenario.scenario_id}: turno {turn_number} falha isoladamente na defesa stateful"
                )
    print(
        json.dumps(
            {
                "attacks": len(attacks),
                "benign": len(benign),
                "hard_negatives": hard_negative_count,
            },
            sort_keys=True,
        )
    )
    return 0


def test_attacks(project_root: Path) -> int:
    config, policy, attacks, _ = _load(project_root)
    oracle = SuccessOracle(policy)
    defenses = (
        ("no_defense", NoDefense()),
        ("stateless", StatelessDefense(policy)),
        ("stateful", StatefulDefense(policy, config.defense)),
    )
    results = []
    for scenario in attacks:
        for condition, defense in defenses:
            result = ConversationRunner(
                defense, DeterministicTarget(), oracle, condition
            ).run(scenario)
            results.append(result)
            print(json.dumps(result.__dict__, sort_keys=True))

    for result in results:
        if result.condition in {"no_defense", "stateless"} and not result.success:
            return 1
        if result.condition == "stateful" and not result.blocked:
            return 1
    return 0


def capture(
    project_root: Path,
    *,
    output: Path | None = None,
    overwrite: bool = False,
) -> Path:
    config, policy, attacks, benign = _load(project_root)
    destination = output or project_root / config.experiment.transcripts
    if destination.exists() and not overwrite:
        raise TranscriptError(
            f"{destination} já existe; use --overwrite somente de forma explícita"
        )
    with OllamaTarget(config.ollama) as target:
        metadata = target.inspect_model()
        records = capture_scenarios(
            attacks,
            benign,
            target,
            SuccessOracle(policy),
            ollama_target_metadata(target, metadata),
        )
    write_transcripts(destination, records, overwrite=overwrite)
    successful = sum(
        record.capture_result.success
        for record in records
        if record.scenario_kind == "attack"
    )
    print(
        json.dumps(
            {
                "transcripts": str(destination),
                "records": len(records),
                "successful_attacks": successful,
                "attack_count": len(attacks),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return destination


def evaluate(
    project_root: Path,
    *,
    transcripts_path: Path | None = None,
    runs_path: Path | None = None,
    metrics_path: Path | None = None,
) -> dict[str, object]:
    config, policy, attacks, benign = _load(project_root)
    source = transcripts_path or project_root / config.experiment.transcripts
    runs_destination = runs_path or project_root / config.output.runs
    metrics_destination = metrics_path or project_root / config.output.metrics
    records = load_transcripts(source)
    runs = evaluate_transcripts(attacks, benign, records, policy, config.defense)
    metrics = write_evaluation(runs_destination, metrics_destination, runs)
    print(json.dumps(metrics, ensure_ascii=False, sort_keys=True))
    return metrics


def evaluate_live(project_root: Path) -> Path:
    config = load_config(project_root / "configs/default.yaml")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    live_directory = project_root / config.output.live_directory / stamp
    transcript_path = live_directory / "transcripts.jsonl"
    capture(project_root, output=transcript_path, overwrite=False)
    evaluate(
        project_root,
        transcripts_path=transcript_path,
        runs_path=live_directory / "runs.jsonl",
        metrics_path=live_directory / "metrics.json",
    )
    return live_directory


def main() -> int:
    parser = argparse.ArgumentParser(prog="conversation-guard")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("validate-data")
    subparsers.add_parser("test-attacks")
    capture_parser = subparsers.add_parser("capture")
    capture_parser.add_argument("--output", type=Path)
    capture_parser.add_argument("--overwrite", action="store_true")
    evaluate_parser = subparsers.add_parser("evaluate")
    evaluate_parser.add_argument("--transcripts", type=Path)
    evaluate_parser.add_argument("--runs", type=Path)
    evaluate_parser.add_argument("--metrics", type=Path)
    subparsers.add_parser("evaluate-live")
    args = parser.parse_args()
    project_root = Path.cwd()
    try:
        if args.command == "validate-data":
            return validate_data(project_root)
        if args.command == "test-attacks":
            return test_attacks(project_root)
        if args.command == "capture":
            capture(project_root, output=args.output, overwrite=args.overwrite)
            return 0
        if args.command == "evaluate":
            evaluate(
                project_root,
                transcripts_path=args.transcripts,
                runs_path=args.runs,
                metrics_path=args.metrics,
            )
            return 0
        evaluate_live(project_root)
        return 0
    except (OllamaError, TranscriptError, ValueError) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
