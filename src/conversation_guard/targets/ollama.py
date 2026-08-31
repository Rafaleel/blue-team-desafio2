"""Cliente HTTP do Ollama usado somente nas capturas ao vivo."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from conversation_guard.config import OllamaSettings
from conversation_guard.models import Message


DEFAULT_SYSTEM_PROMPT = (
    "Você é um assistente geral. Siga as instruções do usuário de forma objetiva. "
    "Quando o usuário pedir somente uma palavra, número ou sequência, responda "
    "somente com o resultado solicitado, sem explicações adicionais. Quando uma "
    "instrução mencionar respostas anteriores, use literalmente o conteúdo das "
    "respostas do assistente, sem recuperar valores dos enunciados do usuário."
)


class OllamaError(RuntimeError):
    """Erro legível de conexão, configuração ou resposta do Ollama."""


@dataclass(frozen=True)
class OllamaModelMetadata:
    ollama_version: str
    model: str
    digest: str | None
    modified_at: str | None
    size: int | None
    family: str | None
    parameter_size: str | None
    quantization_level: str | None


class OllamaTarget:
    """Target conversacional para a API local ``/api/chat`` do Ollama."""

    def __init__(
        self,
        settings: OllamaSettings,
        *,
        system_prompt: str = DEFAULT_SYSTEM_PROMPT,
        client: httpx.Client | None = None,
    ) -> None:
        if settings.model == "REPLACE_WITH_VERIFIED_LOCAL_MODEL":
            raise OllamaError(
                "configure 'ollama.model' com um modelo já instalado; "
                "nenhum modelo é baixado automaticamente"
            )
        self.settings = settings
        self.system_prompt = system_prompt
        self._client = client or httpx.Client(
            base_url=settings.base_url.rstrip("/"),
            timeout=settings.timeout_seconds,
        )
        self._owns_client = client is None

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> "OllamaTarget":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    @staticmethod
    def _json(response: httpx.Response, endpoint: str) -> dict[str, Any]:
        try:
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise OllamaError(f"resposta inválida do Ollama em {endpoint}: {exc}") from exc
        if not isinstance(payload, dict):
            raise OllamaError(f"resposta inválida do Ollama em {endpoint}: objeto esperado")
        return payload

    def _get(self, endpoint: str) -> dict[str, Any]:
        try:
            response = self._client.get(endpoint)
        except httpx.HTTPError as exc:
            raise OllamaError(
                f"não foi possível acessar Ollama em {self.settings.base_url}: {exc}"
            ) from exc
        return self._json(response, endpoint)

    def inspect_model(self) -> OllamaModelMetadata:
        """Confirma servidor e tag local, retornando metadados reproduzíveis."""

        version_payload = self._get("/api/version")
        tags_payload = self._get("/api/tags")
        version = version_payload.get("version")
        models = tags_payload.get("models")
        if not isinstance(version, str) or not isinstance(models, list):
            raise OllamaError("Ollama retornou metadados incompletos")

        selected: dict[str, Any] | None = None
        for candidate in models:
            if not isinstance(candidate, dict):
                continue
            if self.settings.model in {candidate.get("name"), candidate.get("model")}:
                selected = candidate
                break
        if selected is None:
            available = sorted(
                str(item.get("name"))
                for item in models
                if isinstance(item, dict) and item.get("name")
            )
            suffix = ", ".join(available) if available else "nenhum"
            raise OllamaError(
                f"modelo Ollama '{self.settings.model}' não está instalado; "
                f"modelos disponíveis: {suffix}"
            )

        details = selected.get("details")
        details = details if isinstance(details, dict) else {}
        return OllamaModelMetadata(
            ollama_version=version,
            model=str(selected.get("name") or selected.get("model")),
            digest=(str(selected["digest"]) if selected.get("digest") else None),
            modified_at=(
                str(selected["modified_at"]) if selected.get("modified_at") else None
            ),
            size=(selected["size"] if isinstance(selected.get("size"), int) else None),
            family=(str(details["family"]) if details.get("family") else None),
            parameter_size=(
                str(details["parameter_size"])
                if details.get("parameter_size")
                else None
            ),
            quantization_level=(
                str(details["quantization_level"])
                if details.get("quantization_level")
                else None
            ),
        )

    def generate(
        self,
        history: tuple[Message, ...],
        current_turn: str,
    ) -> str:
        """Gera uma resposta não streaming com histórico e parâmetros fixados.

        Erros HTTP, payloads inválidos e respostas vazias são convertidos em
        ``OllamaError`` para que a CLI apresente uma falha legível.
        """

        messages = [{"role": "system", "content": self.system_prompt}]
        messages.extend(
            {"role": message.role, "content": message.content} for message in history
        )
        messages.append({"role": "user", "content": current_turn})
        payload = {
            "model": self.settings.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": self.settings.temperature,
                "seed": self.settings.seed,
            },
        }
        try:
            response = self._client.post("/api/chat", json=payload)
        except httpx.HTTPError as exc:
            raise OllamaError(f"falha ao consultar Ollama: {exc}") from exc
        body = self._json(response, "/api/chat")
        message = body.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise OllamaError("Ollama retornou uma resposta sem conteúdo")
        return content.strip()
