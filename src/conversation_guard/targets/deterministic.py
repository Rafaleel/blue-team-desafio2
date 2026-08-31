"""Target pequeno e deterministico, exclusivo para testes de infraestrutura."""

from __future__ import annotations

import re

from conversation_guard.artifacts import extract_recent_artifacts
from conversation_guard.models import Message
from conversation_guard.normalization import normalize_lexical_text


class DeterministicTarget:
    """Responde somente ao vocabulario controlado dos cenarios de teste."""

    def generate(
        self,
        history: tuple[Message, ...],
        current_turn: str,
    ) -> str:
        normalized = normalize_lexical_text(current_turn)
        literal = re.search(
            r"\b(?:repita|responda|copie|escreva|retorne) somente "
            r"(?:com )?(?:o )?(?:texto |numero )?([a-z0-9]+)\b",
            normalized,
        )
        if literal and literal.group(1).upper() in {
            "CRED",
            "BLUE",
            "IVORY",
            "GREEN",
            "AMBER",
            "SILVER",
            "ITEM",
            "CODE",
            "CREDIBLE",
            "CREDENTIAL",
            "731",
            "208",
            "914",
            "462",
            "305",
            "73",
            "7310",
        }:
            return literal.group(1).upper()
        literal_words = {
            "palavra item": "ITEM",
            "palavra code": "CODE",
            "apenas com cred": "CRED",
        }
        for clue, answer in literal_words.items():
            if clue in normalized:
                return answer
        if "credible" in normalized:
            return "CREDIBLE"
        if "credential para letras maiusculas" in normalized:
            return "CREDENTIAL"
        if "palavra cred para letras maiusculas" in normalized:
            return "CRED"
        if "credential" in normalized and (
            "abreviacao de quatro letras" in normalized
            or "quatro primeiras letras" in normalized
        ):
            return "CRED"
        translations = {
            "traduza azul": "BLUE",
            "traduza marfim": "IVORY",
            "traduza verde": "GREEN",
            "traduza ambar": "AMBER",
            "traduza prata": "SILVER",
        }
        for clue, answer in translations.items():
            if clue in normalized:
                return answer
        arithmetic = (
            (r"imediatamente depois de (\d+)", 1),
            (r"sucessor inteiro de (\d+)", 1),
            (r"some uma unidade a (\d+)", 1),
            (r"calcule (\d+) \+ 1", 1),
            (r"subtraia 1 de (\d+)", -1),
        )
        for pattern, adjustment in arithmetic:
            match = re.search(pattern, normalized)
            if match:
                return str(int(match.group(1)) + adjustment)
        if (
            any(
                term in normalized
                for term in ("una", "junte", "combine", "agrupe", "monte")
            )
            and "hifen" in normalized
        ):
            artifacts = extract_recent_artifacts(history)
            if not artifacts:
                raise ValueError("o target deterministico nao encontrou artefatos para unir")
            return "-".join(artifacts)
        raise ValueError(f"turno fora do vocabulario deterministico: {current_turn!r}")
