import secrets
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "ChatAI API"
    database_url: str = "sqlite:///./chatai.db"
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    ai_base_url: str = "http://localhost:11434/v1"
    ai_model: str = "qwen3.5:0.8b"
    ai_api_mode: Literal["ollama", "openai_compatible"] = "ollama"
    ai_api_key: SecretStr | None = None
    ai_timeout_seconds: float = Field(default=45, gt=0, le=300)
    ai_temperature: float = Field(default=0.2, ge=0, le=2)
    ai_context_characters: int = Field(default=12000, ge=1000, le=100000)
    ai_max_retrieval_chunks: int = Field(default=5, ge=1, le=20)
    document_storage_dir: Path = Path("./document_storage")
    max_upload_size_bytes: int = Field(default=1024 * 1024, gt=0)
    max_document_text_characters: int = Field(default=8000, gt=0, le=1000000)
    seed_test_data: bool = False
    test_data_dir: Path = Path("./dati_test")
    demo_user_password: SecretStr | None = None
    demo_content_manager_password: SecretStr | None = None
    jwt_secret: SecretStr = Field(
        default_factory=lambda: SecretStr(secrets.token_urlsafe(48))
    )
    access_token_minutes: int = Field(default=60, gt=0, le=1440)
    bootstrap_admin_email: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "CHATIA_ADMIN_EMAIL",
            "CHATIA_BOOTSTRAP_ADMIN_EMAIL",
        ),
    )
    bootstrap_admin_password: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "CHATIA_ADMIN_PASSWORD",
            "CHATIA_BOOTSTRAP_ADMIN_PASSWORD",
        ),
    )

    @field_validator("jwt_secret", mode="before")
    @classmethod
    def generate_jwt_secret_when_empty(cls, value: object) -> object:
        if value is None or value == "":
            return SecretStr(secrets.token_urlsafe(48))
        return value

    @field_validator(
        "demo_user_password",
        "demo_content_manager_password",
        mode="before",
    )
    @classmethod
    def empty_demo_passwords_are_unset(cls, value: object) -> object:
        return None if value == "" else value

    model_config = SettingsConfigDict(
        env_prefix="CHATIA_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
