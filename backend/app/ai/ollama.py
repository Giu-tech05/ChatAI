import httpx
from pydantic import BaseModel, ValidationError

from .contracts import (
    AIProviderError,
    CompletionRequest,
    CompletionResponse,
)
from .network import is_private_ai_endpoint


class _OllamaMessage(BaseModel):
    content: str


class _OllamaChatResponse(BaseModel):
    message: _OllamaMessage


class OllamaProvider:
    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout_seconds: float,
        temperature: float = 0.2,
        context_characters: int = 12000,
    ) -> None:
        normalized_url = base_url.rstrip("/")
        self.base_url = (
            normalized_url[:-3]
            if normalized_url.endswith("/v1")
            else normalized_url
        )
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.temperature = temperature
        self.context_characters = context_characters

    def _validate_endpoint(self) -> None:
        if not is_private_ai_endpoint(self.base_url):
            raise AIProviderError(
                503,
                "Il provider AI deve essere raggiungibile solo dalla rete locale o privata.",
            )

    def ensure_available(self) -> None:
        self._validate_endpoint()
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = client.get(f"{self.base_url}/api/tags")
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise AIProviderError(
                504,
                "Ollama non ha risposto entro il tempo previsto.",
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise AIProviderError(
                503,
                f"Ollama ha restituito HTTP {exc.response.status_code}.",
            ) from exc
        except httpx.RequestError as exc:
            raise AIProviderError(
                503,
                "Impossibile raggiungere Ollama.",
            ) from exc

        try:
            payload = response.json()
            models = payload.get("models") if isinstance(payload, dict) else None
            if not isinstance(models, list):
                raise ValueError("Il campo models non contiene una lista.")
            available_models = {
                name
                for item in models
                if isinstance(item, dict)
                for name in (item.get("name"), item.get("model"))
                if isinstance(name, str)
            }
        except (ValueError, TypeError) as exc:
            raise AIProviderError(
                503,
                "Ollama ha restituito un elenco modelli non valido.",
            ) from exc
        if self.model not in available_models:
            raise AIProviderError(
                503,
                f"Il modello configurato '{self.model}' non è disponibile in Ollama.",
            )

    def generate(self, request: CompletionRequest) -> CompletionResponse:
        self._validate_endpoint()
        try:
            timeout_seconds = (
                request.timeout_seconds
                if request.timeout_seconds is not None
                else self.timeout_seconds
            )
            with httpx.Client(timeout=timeout_seconds) as client:
                response = client.post(
                    f"{self.base_url}/api/chat",
                    json={
                        "model": self.model,
                        "messages": [
                            turn.model_dump() for turn in request.history
                        ],
                        "think": False,
                        "stream": False,
                        "options": {"temperature": self.temperature},
                    },
                )
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise AIProviderError(
                504,
                "Ollama non ha risposto entro il tempo previsto.",
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise AIProviderError(
                502,
                f"Ollama ha restituito HTTP {exc.response.status_code}.",
            ) from exc
        except httpx.RequestError as exc:
            raise AIProviderError(
                502,
                "Impossibile raggiungere Ollama.",
            ) from exc

        try:
            payload = _OllamaChatResponse.model_validate(response.json())
        except (ValueError, ValidationError) as exc:
            raise AIProviderError(
                502,
                "Ollama ha restituito una risposta non valida.",
            ) from exc

        content = payload.message.content.strip()
        if not content:
            raise AIProviderError(502, "Ollama ha restituito una risposta vuota.")
        return CompletionResponse(content=content)
