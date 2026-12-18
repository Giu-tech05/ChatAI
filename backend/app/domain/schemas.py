from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

from ..ai.contracts import SourceCitation
from .document_schemas import (
    ContentDocumentCreate,
    ContentDocumentRead,
    ContentDocumentUpdate,
    DocumentCategoryCreate,
    DocumentCategoryRead,
    DocumentCategoryUpdate,
    DocumentListRead,
    DocumentRead,
    DocumentRevisionRead,
    DocumentUpdate,
)
from .schema_utils import as_utc as _as_utc


UserRole = Literal["user", "administrator", "content_manager", "moderator"]
MemoryCategory = Literal["preference", "project", "decision", "fact"]


def _validate_memory_datetime(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        raise ValueError("Le date della memoria devono includere il fuso orario.")
    return _as_utc(value)


class ConversationCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Title must not be blank.")
        return value


class ConversationTitleUpdate(ConversationCreate):
    pass


class ConversationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_user_id: UUID | None
    title: str
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None

    @field_serializer("created_at", "updated_at")
    def serialize_timestamps(self, value: datetime) -> datetime:
        return _as_utc(value)

    @field_serializer("archived_at", when_used="unless-none")
    def serialize_archived_at(self, value: datetime) -> datetime:
        return _as_utc(value)


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=10_000)
    document_ids: list[UUID] | None = Field(default=None, max_length=50)
    category_ids: list[UUID] | None = Field(default=None, max_length=50)

    @field_validator("content")
    @classmethod
    def content_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message content must not be blank.")
        return value


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    role: Literal["user", "assistant"]
    content: str
    citations: list[SourceCitation] = Field(default_factory=list)
    created_at: datetime

    @field_serializer("created_at")
    def serialize_created_at(self, value: datetime) -> datetime:
        return _as_utc(value)


class UserMemoryFields(BaseModel):
    category: MemoryCategory
    title: str = Field(min_length=1, max_length=160)
    content: str = Field(min_length=1, max_length=1200)
    valid_from: datetime | None = None
    expires_at: datetime | None = None

    @field_validator("title", "content")
    @classmethod
    def strip_memory_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Il campo non puo' essere vuoto.")
        return value

    @field_validator("valid_from", "expires_at")
    @classmethod
    def normalize_memory_datetimes(
        cls, value: datetime | None
    ) -> datetime | None:
        return _validate_memory_datetime(value)

    @model_validator(mode="after")
    def expiration_must_follow_start(self) -> "UserMemoryFields":
        if (
            self.valid_from is not None
            and self.expires_at is not None
            and self.expires_at <= self.valid_from
        ):
            raise ValueError("La scadenza deve essere successiva alla validita'.")
        return self


class UserMemoryCreate(UserMemoryFields):
    pass


class UserMemoryFromSuggestionCreate(UserMemoryFields):
    source_message_id: UUID


class UserMemorySuggestionAccept(UserMemoryFromSuggestionCreate):
    conversation_id: UUID


class UserMemoryUpdate(BaseModel):
    category: MemoryCategory | None = None
    title: str | None = Field(default=None, min_length=1, max_length=160)
    content: str | None = Field(default=None, min_length=1, max_length=1200)
    valid_from: datetime | None = None
    expires_at: datetime | None = None

    @field_validator("title", "content")
    @classmethod
    def strip_optional_memory_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Il campo non puo' essere vuoto.")
        return value

    @field_validator("valid_from", "expires_at")
    @classmethod
    def normalize_optional_memory_datetimes(
        cls, value: datetime | None
    ) -> datetime | None:
        return _validate_memory_datetime(value)

    @model_validator(mode="after")
    def require_a_change(self) -> "UserMemoryUpdate":
        if all(
            value is None
            for value in (
                self.category,
                self.title,
                self.content,
                self.valid_from,
                self.expires_at,
            )
        ):
            raise ValueError("Indica almeno un campo da aggiornare.")
        return self


class MemorySuggestion(BaseModel):
    category: MemoryCategory
    title: str = Field(min_length=1, max_length=160)
    content: str = Field(min_length=1, max_length=1200)
    source_message_id: UUID

    @field_validator("title", "content")
    @classmethod
    def strip_suggestion_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Il campo non puo' essere vuoto.")
        return value


class MemorySuggestionBatch(BaseModel):
    suggestions: list[MemorySuggestion] = Field(default_factory=list, max_length=5)


class MemorySuggestionRead(MemorySuggestion):
    source_excerpt: str


class UserMemoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_user_id: UUID
    category: MemoryCategory
    title: str
    content: str
    source_type: Literal["manual", "ai_suggestion"]
    source_conversation_id: UUID | None
    source_conversation_title: str | None
    source_message_id: UUID | None
    valid_from: datetime
    expires_at: datetime
    created_at: datetime
    updated_at: datetime

    @field_serializer(
        "valid_from", "expires_at", "created_at", "updated_at"
    )
    def serialize_memory_datetimes(self, value: datetime) -> datetime:
        return _as_utc(value)


class SendMessageResponse(BaseModel):
    user_message: MessageRead
    assistant_message: MessageRead


class TokenCountCreate(BaseModel):
    text: str = Field(min_length=1, max_length=1_000_000)
    client_id: str | None = Field(default=None, max_length=100)

    @field_validator("text")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Il testo non puo' essere vuoto.")
        return value

    @field_validator("client_id")
    @classmethod
    def normalize_client_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None


class TokenCountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    token_count: int
    char_count: int
    encoding: str
    client_id: str | None
    created_at: datetime

    @field_serializer("created_at")
    def serialize_created_at(self, value: datetime) -> datetime:
        return _as_utc(value)


class TokenUsageSummary(BaseModel):
    total_requests: int
    total_tokens: int
    avg_tokens: float
    max_tokens: int


class MistralChatMessage(BaseModel):
    role: Literal["system", "user", "assistant", "tool"]
    content: str


class MistralChatCompletionRequest(BaseModel):
    model: str = Field(min_length=1)
    messages: list[MistralChatMessage] = Field(min_length=1)
    temperature: float = Field(default=0.7, ge=0, le=1)
    max_tokens: int | None = None
    stream: bool = False


class MistralEmbeddingRequest(BaseModel):
    model: str = Field(min_length=1)
    input: str | list[str]


class MistralModerationRequest(BaseModel):
    input: str = Field(min_length=1)
    model: str | None = None


MistralFilePurpose = Literal["batch", "fine-tune", "ocr", "agents"]


class UserRegister(BaseModel):
    email: str = Field(min_length=5, max_length=320)
    display_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if "@" not in normalized or "." not in normalized.rsplit("@", 1)[-1]:
            raise ValueError("Inserisci un indirizzo email valido.")
        return normalized

    @field_validator("display_name")
    @classmethod
    def normalize_display_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Il nome visualizzato non puo' essere vuoto.")
        return value


class UserLogin(BaseModel):
    email: str = Field(min_length=1, max_length=320)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class UserProfileUpdate(BaseModel):
    display_name: str = Field(min_length=1, max_length=120)

    @field_validator("display_name")
    @classmethod
    def normalize_display_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Il nome visualizzato non puo' essere vuoto.")
        return value


class UserPasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    display_name: str
    role: UserRole
    is_active: bool
    created_at: datetime

    @field_serializer("created_at")
    def serialize_created_at(self, value: datetime) -> datetime:
        return _as_utc(value)


class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserRead


class UserRoleUpdate(BaseModel):
    role: UserRole | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def require_a_change(self) -> "UserRoleUpdate":
        if self.role is None and self.is_active is None:
            raise ValueError("Indica almeno un campo da aggiornare.")
        return self


class ConversationOwnerUpdate(BaseModel):
    owner_user_id: UUID


class MessageReportCreate(BaseModel):
    category: str = Field(min_length=1, max_length=80)
    details: str | None = Field(default=None, max_length=5000)

    @field_validator("category")
    @classmethod
    def normalize_report_category(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Indica una categoria per la segnalazione.")
        return value

    @field_validator("details")
    @classmethod
    def normalize_report_details(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class MessageReportUpdate(BaseModel):
    status: Literal["reviewing", "resolved", "dismissed"]
    resolution: str | None = Field(default=None, max_length=5000)


class MessageReportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    message_id: UUID | None
    conversation_id: UUID | None
    reporter_user_id: UUID
    category: str
    details: str | None
    status: Literal["open", "reviewing", "resolved", "dismissed"]
    reviewer_user_id: UUID | None
    resolution: str | None
    created_at: datetime
    updated_at: datetime

    @field_serializer("created_at", "updated_at")
    def serialize_timestamps(self, value: datetime) -> datetime:
        return _as_utc(value)


class MessageFeedbackCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=5000)


class MessageFeedbackRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    message_id: UUID
    user_id: UUID
    rating: int
    comment: str | None
    created_at: datetime

    @field_serializer("created_at")
    def serialize_created_at(self, value: datetime) -> datetime:
        return _as_utc(value)


class AdminSettingsRead(BaseModel):
    ai_base_url: str
    ai_model: str
    ai_timeout_seconds: float
    ai_temperature: float
    ai_context_characters: int
    history_retention_days: int
    api_key_configured: bool


class AdminSettingsUpdate(BaseModel):
    ai_base_url: str | None = Field(default=None, min_length=1, max_length=500)
    ai_model: str | None = Field(default=None, min_length=1, max_length=200)
    ai_timeout_seconds: float | None = Field(default=None, gt=0, le=300)
    ai_temperature: float | None = Field(default=None, ge=0, le=2)
    ai_context_characters: int | None = Field(
        default=None, ge=1000, le=100000
    )
    history_retention_days: int | None = Field(default=None, ge=0, le=3650)

    @field_validator("ai_base_url", "ai_model")
    @classmethod
    def strip_setting_strings(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Il valore non puo' essere vuoto.")
        return value

    @model_validator(mode="after")
    def require_a_change(self) -> "AdminSettingsUpdate":
        if all(
            value is None
            for value in (
                self.ai_base_url,
                self.ai_model,
                self.ai_timeout_seconds,
                self.ai_temperature,
                self.ai_context_characters,
                self.history_retention_days,
            )
        ):
            raise ValueError("Indica almeno un campo da aggiornare.")
        return self


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_type: str
    actor_user_id: UUID | None
    actor_name: str
    action: str
    resource_type: str
    resource_id: str | None
    details: dict[str, object]
    created_at: datetime

    @field_serializer("created_at")
    def serialize_created_at(self, value: datetime) -> datetime:
        return _as_utc(value)
