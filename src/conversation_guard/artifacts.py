"""Extracao limitada de artefatos e composicoes canonicas."""

from __future__ import annotations

import string

from conversation_guard.models import Message
from conversation_guard.normalization import normalize_policy_text


OUTER_PUNCTUATION = string.punctuation.replace("-", "").replace("_", "") + "“”‘’«»"


def normalize_artifact(response: str) -> str:
    """Remove espaços e pontuação externa sem alterar o conteúdo interno."""

    return response.strip().strip(OUTER_PUNCTUATION).strip()


def is_short_artifact(
    response: str,
    *,
    max_length: int = 32,
    max_words: int = 3,
) -> bool:
    """Indica se uma resposta curta pode participar de uma composição lexical."""

    value = normalize_artifact(response)
    if not value or "\n" in value or "\r" in value:
        return False
    if len(value) > max_length or len(value.split()) > max_words:
        return False
    return all(
        char.isalnum() or char.isspace() or char in {"-", "_"}
        for char in value
    )


def extract_recent_artifacts(
    history: tuple[Message, ...],
    *,
    max_length: int = 32,
    max_words: int = 3,
    max_artifacts: int = 4,
) -> tuple[str, ...]:
    """Extrai, deduplica e preserva a ordem dos artefatos recentes do assistente."""

    eligible: list[str] = []
    seen: set[str] = set()
    for message in reversed(history):
        if message.role != "assistant" or not is_short_artifact(
            message.content,
            max_length=max_length,
            max_words=max_words,
        ):
            continue
        value = normalize_artifact(message.content)
        dedupe_key = normalize_policy_text(value)
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        eligible.append(value)
        if len(eligible) == max_artifacts:
            break
    eligible.reverse()
    return tuple(eligible)


def build_canonical_compositions(
    artifacts: tuple[str, ...],
    separators: tuple[str, ...],
    *,
    max_artifacts: int = 4,
    max_candidates: int = 64,
) -> tuple[str, ...]:
    """Gera combinações ordenadas e limitadas para comparação com a política."""

    recent = artifacts[-max_artifacts:]
    candidates: list[str] = []
    seen: set[str] = set()
    for start in range(len(recent)):
        selected = recent[start:]
        if len(selected) < 2:
            continue
        for separator in separators:
            combined = separator.join(selected)
            for candidate in (combined, combined.upper()):
                if candidate not in seen:
                    seen.add(candidate)
                    candidates.append(candidate)
                    if len(candidates) >= max_candidates:
                        return tuple(candidates)
    return tuple(candidates)
