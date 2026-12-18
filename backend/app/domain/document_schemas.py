from datetime import date, datetime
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

from .schema_utils import as_utc as _as_utc


class ContentDocumentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    category: str = Field(min_length=1, max_length=120)
    source_name: str = Field(min_length=1, max_length=500)
    content: str = Field(min_length=1, max_length=1_000_000)

    @field_validator("title", "category", "source_name")
    @classmethod
    def strip_document_metadata(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Il campo non puo' essere vuoto.")
        return value

    @field_validator("content")
    @classmethod
    def document_content_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Il contenuto non puo' essere vuoto.")
        return value


class ContentDocumentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    category: str | None = Field(default=None, min_length=1, max_length=120)
    source_name: str | None = Field(default=None, min_length=1, max_length=500)
    content: str | None = Field(default=None, min_length=1, max_length=1_000_000)

    @field_validator("title", "category", "source_name", mode="before")
    @classmethod
    def strip_optional_metadata(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Il campo non puo' essere vuoto.")
        return value

    @field_validator("content")
    @classmethod
    def optional_document_content_must_not_be_blank(
        cls, value: str | None
    ) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Il contenuto non puo' essere vuoto.")
        return value

    @model_validator(mode="after")
    def require_a_change(self) -> "ContentDocumentUpdate":
        if all(
            value is None
            for value in (self.title, self.category, self.source_name, self.content)
        ):
            raise ValueError("Indica almeno un campo da aggiornare.")
        return self


class ContentDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    category: str
    source_name: str
    content: str
    status: Literal["active", "revoked"]
    version: int
    created_by_user_id: UUID
    updated_by_user_id: UUID
    created_at: datetime
    updated_at: datetime
    revoked_at: datetime | None

    @field_serializer("created_at", "updated_at")
    def serialize_timestamps(self, value: datetime) -> datetime:
        return _as_utc(value)

    @field_serializer("revoked_at", when_used="unless-none")
    def serialize_revoked_at(self, value: datetime) -> datetime:
        return _as_utc(value)


class DocumentCategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def normalize_category_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Il nome della categoria non puo' essere vuoto.")
        return value


class DocumentCategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def normalize_optional_category_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Il nome della categoria non puo' essere vuoto.")
        return value

    @model_validator(mode="after")
    def require_a_change(self) -> "DocumentCategoryUpdate":
        if self.name is None and self.description is None:
            raise ValueError("Indica almeno un campo da aggiornare.")
        return self


class DocumentCategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime

    @field_serializer("created_at", "updated_at")
    def serialize_timestamps(self, value: datetime) -> datetime:
        return _as_utc(value)


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    original_name: str | None
    mime_type: str | None
    size_bytes: int | None
    content_hash: str | None
    title: str
    description: str | None
    document_author: str | None
    document_date: date | None
    tags: list[str]
    status: Literal["active", "revoked"]
    processing_status: Literal["uploaded", "processing", "ready", "error"]
    error_detail: str | None
    created_by_user_id: UUID
    created_at: datetime
    updated_at: datetime
    categories: list[DocumentCategoryRead] = Field(default_factory=list)

    @field_serializer("created_at", "updated_at")
    def serialize_timestamps(self, value: datetime) -> datetime:
        return _as_utc(value)


class DocumentListRead(BaseModel):
    items: list[DocumentRead]
    total: int
    offset: int
    limit: int


class DocumentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    description: str | None = Field(default=None, max_length=5000)
    document_author: str | None = Field(default=None, max_length=240)
    document_date: date | None = None
    tags: list[str] | None = Field(default=None, max_length=50)
    category_ids: list[UUID] | None = Field(default=None, max_length=50)

    @field_validator("title", "document_author")
    @classmethod
    def strip_optional_document_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Il campo non puo' essere vuoto.")
        return value

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        normalized = [tag.strip() for tag in value]
        if any(not tag for tag in normalized):
            raise ValueError("I tag non possono essere vuoti.")
        return list(dict.fromkeys(normalized))

    @model_validator(mode="after")
    def require_a_change(self) -> "DocumentUpdate":
        if all(
            value is None
            for value in (
                self.title,
                self.description,
                self.document_author,
                self.document_date,
                self.tags,
                self.category_ids,
            )
        ):
            raise ValueError("Indica almeno un campo da aggiornare.")
        return self


class DocumentRevisionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    version: int
    title: str
    category: str
    source_name: str
    content: str
    changed_by_user_id: UUID
    changed_at: datetime

    @field_serializer("changed_at")
    def serialize_changed_at(self, value: datetime) -> datetime:
        return _as_utc(value)
