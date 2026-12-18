from urllib.parse import urlparse

import httpx
from fastapi import Depends
from pydantic import BaseModel, SecretStr, ValidationError
from sqlalchemy.orm import Session

from ..infrastructure.database import get_db
from ..infrastructure.settings import settings
from ..services.app_settings import effective_ai_settings
from .network import is_private_ai_endpoint
from .ollama import OllamaProvider
from .contracts import (
    AIProviderError,
    CompletionRequest,
    CompletionResponse,
)


class _ResponseMessage(BaseModel):
    content: str


class _Choice(BaseModel):
    message: _ResponseMessage


class _CompletionPayload(BaseModel):
    choices: list[_Choice]


class OpenAICompatibleProvider:
    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key: SecretStr | None,
        timeout_seconds: float,
        temperature: float = 0.2,
        context_characters: int = 12000,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds
        self.temperature = temperature
        self.context_characters = context_characters

    def _headers(self) -> dict[str, str]:
        if not is_private_ai_endpoint(self.base_url):
            raise AIProviderError(
                503,
                "Il provider AI deve essere raggiungibile solo dalla rete locale o privata.",
            )
        api_key = (
            self.api_key.get_secret_value()
            if self.api_key is not None
            else ""
        )
        provider_host = urlparse(self.base_url).hostname
        if provider_host in {"api.openai.com", "api.mistral.ai"} and not api_key:
            provider_name = (
                "Mistral" if provider_host == "api.mistral.ai" else "OpenAI"
            )
            raise AIProviderError(
                503,
                f"Configura CHATIA_AI_API_KEY nel file .env per usare {provider_name}.",
            )
        return {"Authorization": f"Bearer {api_key}"} if api_key else {}

    def ensure_available(self) -> None:
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = client.get(
                    f"{self.base_url}/models",
                    headers=self._headers(),
                )
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise AIProviderError(
                504,
                "Il provider AI non ha risposto entro il tempo previsto.",
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise AIProviderError(
                503,
                f"Il provider AI ha restituito HTTP {exc.response.status_code}.",
            ) from exc
        except httpx.RequestError as exc:
            raise AIProviderError(
                503,
                "Impossibile raggiungere il provider AI.",
            ) from exc

        try:
            payload = response.json()
            models = payload.get("data") if isinstance(payload, dict) else None
            if not isinstance(models, list):
                raise ValueError("Il campo data non contiene una lista.")
            available_models = {
                item["id"]
                for item in models
                if isinstance(item, dict) and isinstance(item.get("id"), str)
            }
        except (ValueError, TypeError) as exc:
            raise AIProviderError(
                503,
                "Il provider AI ha restituito un elenco modelli non valido.",
            ) from exc
        if self.model not in available_models:
            raise AIProviderError(
                503,
                f"Il modello configurato '{self.model}' non è disponibile.",
            )

    def generate(self, request: CompletionRequest) -> CompletionResponse:
        try:
            timeout_seconds = (
                request.timeout_seconds
                if request.timeout_seconds is not None
                else self.timeout_seconds
            )
            with httpx.Client(timeout=timeout_seconds) as client:
                response = client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(),
                    json={
                        "model": self.model,
                        "temperature": self.temperature,
                        "messages": [
                            turn.model_dump() for turn in request.history
                        ],
                        "stream": False,
                    },
                )
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise AIProviderError(
                504,
                "Il provider AI non ha risposto entro il tempo previsto.",
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise AIProviderError(
                502,
                f"Il provider AI ha restituito HTTP {exc.response.status_code}.",
            ) from exc
        except httpx.RequestError as exc:
            raise AIProviderError(
                502,
                "Impossibile raggiungere il provider AI.",
            ) from exc

        try:
            payload = _CompletionPayload.model_validate(response.json())
        except (ValueError, ValidationError) as exc:
            raise AIProviderError(
                502,
                "Il provider AI ha restituito una risposta non valida.",
            ) from exc

        if not payload.choices or not payload.choices[0].message.content.strip():
            raise AIProviderError(
                502,
                "Il provider AI ha restituito una risposta vuota.",
            )

        return CompletionResponse(
            content=payload.choices[0].message.content.strip()
        )


def get_ai_provider(
    db: Session = Depends(get_db),
) -> OpenAICompatibleProvider | OllamaProvider:
    (
        base_url,
        model,
        timeout_seconds,
        temperature,
        context_characters,
    ) = effective_ai_settings(db)
    if settings.ai_api_mode == "ollama":
        return OllamaProvider(
            base_url=base_url,
            model=model,
            timeout_seconds=timeout_seconds,
            temperature=temperature,
            context_characters=context_characters,
        )
    return OpenAICompatibleProvider(
        base_url=base_url,
        model=model,
        api_key=settings.ai_api_key,
        timeout_seconds=timeout_seconds,
        temperature=temperature,
        context_characters=context_characters,
    )
