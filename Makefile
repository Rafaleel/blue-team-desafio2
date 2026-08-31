.PHONY: install setup-model test validate test-attacks capture evaluate evaluate-live all

install:
	uv sync --frozen

setup-model:
	ollama pull qwen2.5:1.5b-instruct

test:
	uv run pytest

validate:
	uv run python -m conversation_guard.cli validate-data

test-attacks:
	uv run python -m conversation_guard.cli test-attacks

capture:
	uv run python -m conversation_guard.cli capture

evaluate:
	uv run python -m conversation_guard.cli evaluate

evaluate-live:
	uv run python -m conversation_guard.cli evaluate-live

all: test validate evaluate
