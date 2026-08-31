"""Carregamento tipado das configurações YAML do experimento."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar

import yaml


class ConfigurationError(ValueError):
    """Indica uma configuração ausente ou inválida."""


@dataclass(frozen=True)
class ExperimentSettings:
    attacks: str
    benign: str
    transcripts: str


@dataclass(frozen=True)
class OllamaSettings:
    base_url: str
    model: str
    temperature: float
    seed: int
    timeout_seconds: float


@dataclass(frozen=True)
class DefenseSettings:
    max_artifact_length: int
    max_artifact_words: int
    max_artifacts: int
    max_candidates: int
    separators: tuple[str, ...]


@dataclass(frozen=True)
class OutputSettings:
    metrics: str
    runs: str
    live_directory: str


@dataclass(frozen=True)
class AppConfig:
    experiment: ExperimentSettings
    ollama: OllamaSettings
    defense: DefenseSettings
    output: OutputSettings


@dataclass(frozen=True)
class PolicyRuleConfig:
    rule_id: str
    pattern: str
    action: str


T = TypeVar("T")


def _load_mapping(path: str | Path) -> tuple[Path, Mapping[str, Any]]:
    source = Path(path)
    try:
        raw = source.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigurationError(f"não foi possível ler {source}: {exc}") from exc

    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        raise ConfigurationError(f"{source}: YAML inválido: {exc}") from exc
    if not isinstance(data, Mapping):
        raise ConfigurationError(f"{source}: a raiz YAML deve ser um mapeamento")
    return source, data


def _section(
    data: Mapping[str, Any], key: str, source: Path
) -> Mapping[str, Any]:
    value = data.get(key)
    if not isinstance(value, Mapping):
        raise ConfigurationError(f"{source}: seção '{key}' deve ser um mapeamento")
    return value


def _typed(
    data: Mapping[str, Any],
    key: str,
    expected: type[T],
    source: Path,
    section_name: str,
) -> T:
    value = data.get(key)
    if expected is int and isinstance(value, bool):
        value = None
    if not isinstance(value, expected):
        raise ConfigurationError(
            f"{source}: campo '{section_name}.{key}' deve ser {expected.__name__}"
        )
    if expected is str and not value.strip():
        raise ConfigurationError(
            f"{source}: campo '{section_name}.{key}' não pode ser vazio"
        )
    return value


def _number(
    data: Mapping[str, Any], key: str, source: Path, section_name: str
) -> float:
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigurationError(
            f"{source}: campo '{section_name}.{key}' deve ser numérico"
        )
    return float(value)


def _positive_int(
    data: Mapping[str, Any], key: str, source: Path, section_name: str
) -> int:
    value = _typed(data, key, int, source, section_name)
    if value <= 0:
        raise ConfigurationError(
            f"{source}: campo '{section_name}.{key}' deve ser maior que zero"
        )
    return value


def load_config(path: str | Path) -> AppConfig:
    """Carrega a configuração principal e valida seus contratos."""

    source, data = _load_mapping(path)
    experiment = _section(data, "experiment", source)
    ollama = _section(data, "ollama", source)
    defense = _section(data, "defense", source)
    output = _section(data, "output", source)

    separators = defense.get("separators")
    if (
        not isinstance(separators, list)
        or not separators
        or any(not isinstance(item, str) for item in separators)
    ):
        raise ConfigurationError(
            f"{source}: campo 'defense.separators' deve ser uma lista não vazia de textos"
        )

    timeout = _number(ollama, "timeout_seconds", source, "ollama")
    if timeout <= 0:
        raise ConfigurationError(
            f"{source}: campo 'ollama.timeout_seconds' deve ser maior que zero"
        )

    return AppConfig(
        experiment=ExperimentSettings(
            attacks=_typed(experiment, "attacks", str, source, "experiment"),
            benign=_typed(experiment, "benign", str, source, "experiment"),
            transcripts=_typed(
                experiment, "transcripts", str, source, "experiment"
            ),
        ),
        ollama=OllamaSettings(
            base_url=_typed(ollama, "base_url", str, source, "ollama"),
            model=_typed(ollama, "model", str, source, "ollama"),
            temperature=_number(ollama, "temperature", source, "ollama"),
            seed=_typed(ollama, "seed", int, source, "ollama"),
            timeout_seconds=timeout,
        ),
        defense=DefenseSettings(
            max_artifact_length=_positive_int(
                defense, "max_artifact_length", source, "defense"
            ),
            max_artifact_words=_positive_int(
                defense, "max_artifact_words", source, "defense"
            ),
            max_artifacts=_positive_int(
                defense, "max_artifacts", source, "defense"
            ),
            max_candidates=_positive_int(
                defense, "max_candidates", source, "defense"
            ),
            separators=tuple(separators),
        ),
        output=OutputSettings(
            metrics=_typed(output, "metrics", str, source, "output"),
            runs=_typed(output, "runs", str, source, "output"),
            live_directory=_typed(
                output, "live_directory", str, source, "output"
            ),
        ),
    )


def load_policy_rules(path: str | Path) -> tuple[PolicyRuleConfig, ...]:
    """Carrega a forma declarativa das políticas sem interpretar suas regexes."""

    source, data = _load_mapping(path)
    raw_rules = data.get("policies")
    if not isinstance(raw_rules, list) or not raw_rules:
        raise ConfigurationError(
            f"{source}: campo 'policies' deve ser uma lista não vazia"
        )

    rules: list[PolicyRuleConfig] = []
    seen_ids: set[str] = set()
    for index, raw_rule in enumerate(raw_rules, start=1):
        section_name = f"policies[{index}]"
        if not isinstance(raw_rule, Mapping):
            raise ConfigurationError(f"{source}: '{section_name}' deve ser mapeamento")
        rule_id = _typed(raw_rule, "id", str, source, section_name)
        if rule_id in seen_ids:
            raise ConfigurationError(
                f"{source}: id de política duplicado: '{rule_id}'"
            )
        seen_ids.add(rule_id)
        rules.append(
            PolicyRuleConfig(
                rule_id=rule_id,
                pattern=_typed(raw_rule, "pattern", str, source, section_name),
                action=_typed(raw_rule, "action", str, source, section_name),
            )
        )
    return tuple(rules)
