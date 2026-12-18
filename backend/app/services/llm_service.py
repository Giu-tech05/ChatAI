from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class GenerationRequest:
    instructions: str
    input_text: str


@dataclass(frozen=True)
class GenerationResult:
    text: str
    model: str
    provider_request_id: str | None = None


class LanguageModel(Protocol):
    def generate(self, request: GenerationRequest) -> GenerationResult: ...


class EmptyModelOutput(RuntimeError):
    pass


class ChatService:
    def __init__(self, model: LanguageModel):
        self.model = model

    def answer(self, question: str) -> GenerationResult:
        normalized = question.strip()
        if not normalized:
            raise ValueError("La domanda non può essere vuota")
        result = self.model.generate(
            GenerationRequest(
                instructions="Rispondi usando soltanto il contesto autorizzato.",
                input_text=normalized,
            )
        )
        if not result.text.strip():
            raise EmptyModelOutput("Il provider ha restituito un output vuoto")
        return result


class OpenAIResponsesAdapter:
    """Adapter minimale; il client è iniettato per rendere il codice testabile."""

    def __init__(self, client, *, model: str):
        self.client = client
        self.model = model

    def generate(self, request: GenerationRequest) -> GenerationResult:
        response = self.client.responses.create(
            model=self.model,
            instructions=request.instructions,
            input=request.input_text,
        )
        return GenerationResult(
            text=response.output_text,
            model=self.model,
            provider_request_id=getattr(response, "_request_id", None),
        )

