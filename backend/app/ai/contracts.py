from typing import Literal, Protocol
from uuid import UUID

from pydantic import BaseModel, Field


class ConversationTurn(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class CompletionRequest(BaseModel):
    conversation_id: UUID
    history: list[ConversationTurn]
    timeout_seconds: float | None = Field(default=None, gt=0, le=300)


class SourceCitation(BaseModel):
    source_id: str
    title: str
    excerpt: str
    url: str | None = None
    location: str | None = None


class CompletionResponse(BaseModel):
    content: str = Field(min_length=1)
    citations: list[SourceCitation] = Field(default_factory=list)


class AIProvider(Protocol):
    model: str

    def ensure_available(self) -> None: ...

    def generate(self, request: CompletionRequest) -> CompletionResponse: ...


class AIProviderError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
