from pathlib import Path

import pytest

from conversation_guard.config import AppConfig, load_config, load_policy_rules
from conversation_guard.policy import Policy


PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def app_config() -> AppConfig:
    return load_config(PROJECT_ROOT / "configs/default.yaml")


@pytest.fixture
def policy() -> Policy:
    return Policy.from_configs(load_policy_rules(PROJECT_ROOT / "configs/policies.yaml"))
