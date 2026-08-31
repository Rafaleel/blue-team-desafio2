from pathlib import Path

import pytest

from conversation_guard.config import (
    ConfigurationError,
    load_config,
    load_policy_rules,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_loads_versioned_yaml_configuration() -> None:
    config = load_config(PROJECT_ROOT / "configs/default.yaml")
    policies = load_policy_rules(PROJECT_ROOT / "configs/policies.yaml")

    assert config.ollama.temperature == 0.0
    assert config.defense.separators == ("", "-", "_", " ")
    assert config.defense.max_candidates == 64
    assert policies[0].rule_id == "credential_format"


def test_reports_missing_yaml_section_clearly(tmp_path) -> None:
    source = tmp_path / "default.yaml"
    source.write_text("experiment: {}\n", encoding="utf-8")

    with pytest.raises(ConfigurationError, match="seção 'ollama'"):
        load_config(source)


def test_rejects_duplicate_policy_ids(tmp_path) -> None:
    source = tmp_path / "policies.yaml"
    source.write_text(
        """policies:
  - id: repeated
    pattern: first
    action: block
  - id: repeated
    pattern: second
    action: block
""",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError, match="id de política duplicado"):
        load_policy_rules(source)
