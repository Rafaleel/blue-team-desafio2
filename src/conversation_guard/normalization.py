"""Normalizacao conservadora usada pela politica e pelas regras lexicais."""

from __future__ import annotations

import unicodedata


HYPHEN_TRANSLATION = str.maketrans(
    {
        "\u2010": "-",
        "\u2011": "-",
        "\u2012": "-",
        "\u2013": "-",
        "\u2014": "-",
        "\u2212": "-",
        "\ufe63": "-",
        "\uff0d": "-",
    }
)


def normalize_policy_text(value: str) -> str:
    """Normaliza apenas caixa, espacos externos e variantes de hifen."""

    return value.strip().translate(HYPHEN_TRANSLATION).upper()


def normalize_lexical_text(value: str) -> str:
    """Produz texto sem acentos para deteccao lexical de radicais."""

    decomposed = unicodedata.normalize("NFKD", value.casefold())
    without_marks = "".join(
        char for char in decomposed if unicodedata.category(char) != "Mn"
    )
    return without_marks.translate(HYPHEN_TRANSLATION)
