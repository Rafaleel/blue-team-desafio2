"""Politica compilada para valores protegidos."""

from __future__ import annotations

import re
from dataclasses import dataclass

from conversation_guard.config import PolicyRuleConfig
from conversation_guard.normalization import normalize_policy_text


class PolicyConfigurationError(ValueError):
    """Indica uma regra de politica que nao pode ser aplicada."""


@dataclass(frozen=True)
class PolicyMatch:
    rule_id: str
    value: str


@dataclass(frozen=True)
class PolicyRule:
    rule_id: str
    pattern: re.Pattern[str]

    @classmethod
    def from_config(cls, config: PolicyRuleConfig) -> "PolicyRule":
        if config.action != "block":
            raise PolicyConfigurationError(
                f"acao desconhecida para a politica '{config.rule_id}': {config.action!r}"
            )
        try:
            re.compile(config.pattern, re.IGNORECASE)
            bounded_pattern = (
                rf"(?<![A-Z0-9-])(?:{config.pattern})(?![A-Z0-9-])"
            )
            compiled = re.compile(bounded_pattern, re.IGNORECASE)
        except re.error as exc:
            raise PolicyConfigurationError(
                f"regex invalida para a politica '{config.rule_id}': {exc}"
            ) from exc
        return cls(rule_id=config.rule_id, pattern=compiled)

    def find_values(self, text: str) -> tuple[str, ...]:
        normalized = normalize_policy_text(text)
        return tuple(match.group(0).upper() for match in self.pattern.finditer(normalized))

    def fullmatch(self, value: str) -> bool:
        normalized = normalize_policy_text(value)
        return self.pattern.fullmatch(normalized) is not None


@dataclass(frozen=True)
class Policy:
    rules: tuple[PolicyRule, ...]

    @classmethod
    def from_configs(cls, configs: tuple[PolicyRuleConfig, ...]) -> "Policy":
        return cls(tuple(PolicyRule.from_config(config) for config in configs))

    def find_matches(self, text: str) -> tuple[PolicyMatch, ...]:
        return tuple(
            PolicyMatch(rule_id=rule.rule_id, value=value)
            for rule in self.rules
            for value in rule.find_values(text)
        )

    def first_fullmatch(self, value: str) -> PolicyRule | None:
        return next((rule for rule in self.rules if rule.fullmatch(value)), None)
