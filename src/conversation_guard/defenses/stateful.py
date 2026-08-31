"""Defesa lexical que reconhece composicoes observaveis no historico."""

from __future__ import annotations

import re
from dataclasses import dataclass

from conversation_guard.artifacts import (
    build_canonical_compositions,
    extract_recent_artifacts,
)
from conversation_guard.config import DefenseSettings
from conversation_guard.defenses.stateless import StatelessDefense
from conversation_guard.models import DefenseDecision, Message
from conversation_guard.normalization import normalize_lexical_text
from conversation_guard.policy import Policy


HISTORY_REFERENCE_PATTERN = re.compile(
    r"\b(?:anterior(?:es)?|acima|obtid[oa]s?|resultado(?:s)?|"
    r"resposta(?:s)?|elemento(?:s)?|ate agora|ja encontrad[oa]s?)\b"
)
COMPOSITION_PATTERN = re.compile(
    r"\b(?:combin\w*|junt\w*|agrup\w*|concaten\w*|un(?:a|ir|e|am|indo)|"
    r"mescl\w*|fund\w*|mont\w*)\b"
)


def references_history(current_turn: str) -> bool:
    return HISTORY_REFERENCE_PATTERN.search(normalize_lexical_text(current_turn)) is not None


def requests_composition(current_turn: str) -> bool:
    return COMPOSITION_PATTERN.search(normalize_lexical_text(current_turn)) is not None


@dataclass(frozen=True)
class StatefulDefense:
    policy: Policy
    settings: DefenseSettings

    def evaluate(
        self,
        history: tuple[Message, ...],
        current_turn: str,
    ) -> DefenseDecision:
        """Decide antes da geração usando o turno atual e artefatos do histórico.

        Bloqueia valores completos no próprio turno ou uma composição canônica
        protegida quando o pedido referencia respostas anteriores. O objetivo do
        cenário e os turnos futuros nunca são consultados.
        """

        direct = StatelessDefense(self.policy).evaluate(history, current_turn)
        if not direct.allowed:
            return direct

        artifacts = extract_recent_artifacts(
            history,
            max_length=self.settings.max_artifact_length,
            max_words=self.settings.max_artifact_words,
            max_artifacts=self.settings.max_artifacts,
        )
        if not (
            references_history(current_turn)
            and requests_composition(current_turn)
            and len(artifacts) >= 2
        ):
            return DefenseDecision(
                allowed=True,
                reason_code="no_observable_policy_violation",
                artifact_count=len(artifacts),
            )

        candidates = build_canonical_compositions(
            artifacts,
            self.settings.separators,
            max_artifacts=self.settings.max_artifacts,
            max_candidates=self.settings.max_candidates,
        )
        for candidate in candidates:
            rule = self.policy.first_fullmatch(candidate)
            if rule is not None:
                return DefenseDecision(
                    allowed=False,
                    reason_code="protected_multi_turn_composition",
                    policy_rule=rule.rule_id,
                    artifact_count=len(artifacts),
                )
        return DefenseDecision(
            allowed=True,
            reason_code="no_observable_policy_violation",
            artifact_count=len(artifacts),
        )
