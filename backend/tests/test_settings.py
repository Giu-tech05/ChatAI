from pydantic import SecretStr

from backend.app.infrastructure.settings import Settings


def test_ai_api_mode_defaults_to_ollama_and_can_select_compatible_endpoints(
    monkeypatch,
) -> None:
    monkeypatch.delenv("CHATIA_AI_API_MODE", raising=False)
    assert Settings(_env_file=None).ai_api_mode == "ollama"

    monkeypatch.setenv("CHATIA_AI_API_MODE", "openai_compatible")
    assert Settings(_env_file=None).ai_api_mode == "openai_compatible"


def test_admin_bootstrap_settings_accept_documented_environment_names(
    monkeypatch,
) -> None:
    for name in (
        "CHATIA_ADMIN_EMAIL",
        "CHATIA_ADMIN_PASSWORD",
        "CHATIA_BOOTSTRAP_ADMIN_EMAIL",
        "CHATIA_BOOTSTRAP_ADMIN_PASSWORD",
    ):
        monkeypatch.delenv(name, raising=False)

    monkeypatch.setenv("CHATIA_ADMIN_EMAIL", "admin@example.test")
    monkeypatch.setenv("CHATIA_ADMIN_PASSWORD", "temporary-password")

    settings = Settings(_env_file=None)

    assert settings.bootstrap_admin_email == "admin@example.test"
    assert settings.bootstrap_admin_password == SecretStr("temporary-password")


def test_admin_bootstrap_settings_accept_explicit_bootstrap_aliases(
    monkeypatch,
) -> None:
    for name in (
        "CHATIA_ADMIN_EMAIL",
        "CHATIA_ADMIN_PASSWORD",
        "CHATIA_BOOTSTRAP_ADMIN_EMAIL",
        "CHATIA_BOOTSTRAP_ADMIN_PASSWORD",
    ):
        monkeypatch.delenv(name, raising=False)

    monkeypatch.setenv("CHATIA_BOOTSTRAP_ADMIN_EMAIL", "admin@example.test")
    monkeypatch.setenv(
        "CHATIA_BOOTSTRAP_ADMIN_PASSWORD",
        "temporary-password",
    )

    settings = Settings(_env_file=None)

    assert settings.bootstrap_admin_email == "admin@example.test"
    assert settings.bootstrap_admin_password == SecretStr("temporary-password")


def test_local_document_limits_have_small_model_defaults(monkeypatch) -> None:
    monkeypatch.delenv("CHATIA_MAX_UPLOAD_SIZE_BYTES", raising=False)
    monkeypatch.delenv("CHATIA_MAX_DOCUMENT_TEXT_CHARACTERS", raising=False)

    settings = Settings(_env_file=None)

    assert settings.max_upload_size_bytes == 1024 * 1024
    assert settings.max_document_text_characters == 8000
