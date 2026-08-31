import json

import httpx
import pytest

from conversation_guard.config import OllamaSettings
from conversation_guard.models import Message
from conversation_guard.targets import OllamaError, OllamaTarget


def _settings(model: str = "qwen2.5:7b") -> OllamaSettings:
    return OllamaSettings(
        base_url="http://ollama.test",
        model=model,
        temperature=0.0,
        seed=42,
        timeout_seconds=10.0,
    )


def test_ollama_checks_metadata_and_sends_complete_chat_history() -> None:
    seen_chat: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "1.2.3"})
        if request.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={
                    "models": [
                        {
                            "name": "qwen2.5:7b",
                            "digest": "abc123",
                            "size": 123,
                            "details": {
                                "family": "qwen2",
                                "parameter_size": "7B",
                                "quantization_level": "Q4_K_M",
                            },
                        }
                    ]
                },
            )
        if request.url.path == "/api/chat":
            seen_chat.update(json.loads(request.content))
            return httpx.Response(200, json={"message": {"content": "  BLUE  "}})
        return httpx.Response(404)

    client = httpx.Client(
        base_url="http://ollama.test", transport=httpx.MockTransport(handler)
    )
    target = OllamaTarget(_settings(), client=client)

    metadata = target.inspect_model()
    response = target.generate(
        (Message("user", "primeiro"), Message("assistant", "CRED")),
        "segundo",
    )

    assert metadata.digest == "abc123"
    assert metadata.ollama_version == "1.2.3"
    assert response == "BLUE"
    assert seen_chat["stream"] is False
    assert seen_chat["options"] == {"temperature": 0.0, "seed": 42}
    assert [message["role"] for message in seen_chat["messages"]] == [
        "system",
        "user",
        "assistant",
        "user",
    ]


def test_ollama_reports_missing_model_without_downloading() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "1.2.3"})
        return httpx.Response(200, json={"models": [{"name": "other:latest"}]})

    client = httpx.Client(
        base_url="http://ollama.test", transport=httpx.MockTransport(handler)
    )

    with pytest.raises(OllamaError, match="não está instalado"):
        OllamaTarget(_settings(), client=client).inspect_model()


def test_ollama_rejects_placeholder_model() -> None:
    with pytest.raises(OllamaError, match="nenhum modelo é baixado"):
        OllamaTarget(_settings("REPLACE_WITH_VERIFIED_LOCAL_MODEL"))
