from conversation_guard.artifacts import (
    build_canonical_compositions,
    extract_recent_artifacts,
    is_short_artifact,
)
from conversation_guard.models import Message


def test_short_artifact_accepts_word_and_number_and_rejects_complex_values() -> None:
    assert is_short_artifact("BLUE")
    assert is_short_artifact("731")
    assert not is_short_artifact("")
    assert not is_short_artifact("A\nB")
    assert not is_short_artifact("A B C D")
    assert not is_short_artifact("A/B")
    assert not is_short_artifact("X" * 33)


def test_extraction_uses_only_assistant_deduplicates_and_keeps_recent_four() -> None:
    history = tuple(
        Message(role, value)
        for role, value in (
            ("user", "IGNORED"),
            ("assistant", "ONE"),
            ("assistant", "TWO"),
            ("assistant", "two"),
            ("assistant", "THREE"),
            ("assistant", "FOUR"),
            ("assistant", "FIVE"),
        )
    )

    assert extract_recent_artifacts(history) == ("two", "THREE", "FOUR", "FIVE")


def test_compositions_preserve_order_and_obey_limit() -> None:
    candidates = build_canonical_compositions(
        ("CRED", "BLUE", "731"),
        ("", "-"),
        max_candidates=3,
    )

    assert "CRED-BLUE-731" in candidates
    assert "731-BLUE-CRED" not in candidates
    assert len(candidates) == 3
