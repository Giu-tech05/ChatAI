import asyncio
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from io import BytesIO
import json
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.ai.contracts import (
    AIProviderError,
    CompletionRequest,
    CompletionResponse,
)
from backend.app.ai.openai_compatible import (
    OpenAICompatibleProvider,
    get_ai_provider,
)
from backend.app.ai.ollama import OllamaProvider
from backend.app.ai.mistral import MistralAPIClient
from backend.app.ai import ollama, openai_compatible
from backend.app.infrastructure.database import Base, get_db
from backend.app.infrastructure.models import User
from backend.app.main import create_app
from backend.app.services.bootstrap import create_bootstrap_admin
from backend.app.infrastructure.settings import settings


class FakeAIProvider:
    model = "test-model"

    def generate(self, request: CompletionRequest) -> CompletionResponse:
        history = " | ".join(
            f"{turn.role}: {turn.content}" for turn in request.history
        )
        return CompletionResponse(content=history)


class FailingAIProvider:
    def generate(self, _request: CompletionRequest) -> CompletionResponse:
        raise AIProviderError(502, "Provider non disponibile.")


class SuggestingAIProvider:
    model = "suggestion-test-model"

    def generate(self, request: CompletionRequest) -> CompletionResponse:
        messages = json.loads(request.history[-1].content)
        return CompletionResponse(
            content=json.dumps(
                {
                    "suggestions": [
                        {
                            "category": "project",
                            "title": "Progetto Alpha",
                            "content": "L'utente preferisce risposte concise.",
                            "source_message_id": messages[0]["id"],
                        }
                    ]
                }
            )
        )


class CapturingAIProvider:
    model = "capturing-test-model"
    histories: list[list] = []

    def generate(self, request: CompletionRequest) -> CompletionResponse:
        self.histories.append(request.history)
        return CompletionResponse(content="Risposta acquisita.")


class TitleGeneratingAIProvider:
    model = "title-test-model"
    requests: list[CompletionRequest] = []
    title_content = "Analisi del catalogo prodotti"
    fail_title_generation = False

    def generate(self, request: CompletionRequest) -> CompletionResponse:
        self.requests.append(request)
        if request.timeout_seconds is not None:
            if self.fail_title_generation:
                raise AIProviderError(504, "Timeout del titolo.")
            return CompletionResponse(content=self.title_content)
        return CompletionResponse(content="Risposta acquisita.")


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(bind=engine, expire_on_commit=False)

    def override_get_db() -> Generator[Session, None, None]:
        with test_session() as session:
            yield session

    application = create_app(initialize_database=False)
    application.dependency_overrides[get_db] = override_get_db
    application.dependency_overrides[get_ai_provider] = FakeAIProvider
    try:
        with TestClient(application) as test_client:
            registered = test_client.post(
                "/api/v1/auth/register",
                json={
                    "email": "primary@example.test",
                    "display_name": "Primary",
                    "password": "test-password-123",
                },
            )
            assert registered.status_code == 201
            logged_in = test_client.post(
                "/api/v1/auth/login",
                json={
                    "email": "primary@example.test",
                    "password": "test-password-123",
                },
            )
            assert logged_in.status_code == 200
            test_client.headers["Authorization"] = (
                f"Bearer {logged_in.json()['access_token']}"
            )
            yield test_client
    finally:
        application.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def register_user(
    client: TestClient,
    email: str,
    *,
    password: str = "another-password-123",
) -> str:
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "display_name": email.split("@")[0],
            "password": password,
        },
    )
    assert registered.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    return login.json()["access_token"]


def assign_role(client: TestClient, email: str, role: str) -> None:
    db_override = client.app.dependency_overrides[get_db]
    session_generator = db_override()
    db = next(session_generator)
    try:
        user = db.query(User).filter(User.email == email).one()
        user.role = role
        db.commit()
    finally:
        session_generator.close()


def seed_text_document(client: TestClient, content: str) -> str:
    assign_role(client, "primary@example.test", "content_manager")
    response = client.post(
        "/api/v1/content/documents",
        json={
            "title": "Contesto test",
            "category": "test",
            "source_name": "contesto.txt",
            "content": content,
        },
    )
    assert response.status_code == 201
    assign_role(client, "primary@example.test", "user")
    return response.json()["id"]


def test_versioned_health_and_api_error_contract(client: TestClient) -> None:
    for path in ("/health", "/api/v1/health"):
        health = client.get(path)
        assert health.status_code == 200
        assert health.json() == {"status": "ok"}
        assert health.headers["x-request-id"]

    readiness = client.get("/api/v1/health/ready")
    assert readiness.status_code == 200
    assert readiness.json() == {"status": "ready"}
    assert readiness.headers["x-request-id"]
    legacy_readiness = client.get("/health/ready")
    assert legacy_readiness.status_code == 200
    assert legacy_readiness.json() == {"status": "ready"}

    missing = client.get(
        "/api/v1/conversations/00000000-0000-0000-0000-000000000000"
    )
    missing_body = missing.json()
    assert missing.status_code == 404
    assert missing_body["code"] == "NOT_FOUND"
    assert missing_body["message"] == missing_body["detail"]
    assert missing_body["request_id"] == missing.headers["x-request-id"]

    invalid = client.post(
        "/api/v1/conversations",
        json={"title": ["private-value"]},
    )
    invalid_body = invalid.json()
    assert invalid.status_code == 422
    assert invalid_body["code"] == "VALIDATION_ERROR"
    assert invalid_body["message"]
    assert invalid_body["request_id"] == invalid.headers["x-request-id"]
    assert isinstance(invalid_body["detail"], list)
    assert "private-value" not in invalid.text
    assert all("input" not in item for item in invalid_body["detail"])

    def raise_unexpected_error() -> None:
        raise RuntimeError("internal-diagnostic")

    error_app = create_app(initialize_database=False)
    error_app.add_api_route(
        "/_test/unexpected-error",
        raise_unexpected_error,
        methods=["GET"],
    )
    with TestClient(error_app, raise_server_exceptions=False) as error_client:
        unexpected = error_client.get("/_test/unexpected-error")
    unexpected_body = unexpected.json()
    assert unexpected.status_code == 500
    assert unexpected_body["code"] == "INTERNAL_SERVER_ERROR"
    assert unexpected_body["message"] == "Errore interno del server."
    assert unexpected_body["detail"] == unexpected_body["message"]
    assert unexpected_body["request_id"] == unexpected.headers["x-request-id"]
    assert "internal-diagnostic" not in unexpected.text

    schema = client.get("/openapi.json").json()
    assert "/api/v1/health" in schema["paths"]
    assert "/api/v1/health/ready" in schema["paths"]
    documented_error = schema["paths"]["/api/v1/conversations"]["post"][
        "responses"
    ]["422"]["content"]["application/json"]["schema"]["$ref"]
    assert documented_error == "#/components/schemas/APIErrorResponse"
    assert "APIErrorResponse" in schema["components"]["schemas"]


def test_token_usage_endpoints(client: TestClient) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "encoding": "cl100k_base"}

    first_text = "Ciao mondo"
    first = client.post(
        "/api/count",
        json={"text": first_text, "client_id": "locust"},
    )
    second = client.post(
        "/api/count",
        json={"text": "Questo è un altro testo", "client_id": "locust"},
    )
    other = client.post(
        "/api/count",
        json={"text": "Altro client", "client_id": "other"},
    )
    assert first.status_code == second.status_code == other.status_code == 200

    first_log = first.json()
    assert first_log["token_count"] > 0
    assert first_log["char_count"] == len(first_text)
    assert first_log["encoding"] == "cl100k_base"
    assert first_log["client_id"] == "locust"
    assert "text" not in first_log
    assert client.get(f"/api/count/{first_log['id']}").json() == first_log
    assert client.get("/api/count/999999").status_code == 404

    usage = client.get("/api/usage", params={"client_id": "locust"}).json()
    assert usage["total_requests"] == 2
    assert usage["total_tokens"] == (
        first.json()["token_count"] + second.json()["token_count"]
    )
    assert usage["avg_tokens"] == round(usage["total_tokens"] / 2, 2)
    assert usage["max_tokens"] == max(
        first.json()["token_count"], second.json()["token_count"]
    )
    assert client.get("/api/usage/locust/tokens").json() == {
        "client_id": "locust",
        "total_tokens": usage["total_tokens"],
    }

    rejected = client.post("/api/count", json={"text": ""})
    assert rejected.status_code == 422


def test_external_mistral_proxy_is_not_exposed(client: TestClient) -> None:
    response = client.post(
        "/api/v1/mistral/chat/completions",
        json={
            "model": "mistral-large-latest",
            "messages": [{"role": "user", "content": "Ciao"}],
        },
    )
    assert response.status_code == 404


def test_conversation_messages_and_archive_flow(client: TestClient) -> None:
    seed_text_document(client, "Ciao. Come stai?")
    created = client.post(
        "/api/v1/conversations",
        json={"title": "  Progetto Alpha  "},
    )
    assert created.status_code == 201
    conversation = created.json()
    conversation_id = conversation["id"]
    assert conversation["title"] == "Progetto Alpha"

    sent = client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "  Ciao  "},
    )
    assert sent.status_code == 201
    assert sent.json()["user_message"]["content"] == "Ciao"
    assert sent.json()["user_message"]["role"] == "user"
    assert sent.json()["assistant_message"]["content"].startswith(
        "system: Ogni fonte contiene il testo estratto completo"
    )
    assert "user: Ciao" in sent.json()["assistant_message"]["content"]
    assert sent.json()["assistant_message"]["citations"][0]["title"] == (
        "Contesto test"
    )
    assert sent.json()["assistant_message"]["role"] == "assistant"
    message_time = datetime.fromisoformat(
        sent.json()["user_message"]["created_at"].replace("Z", "+00:00")
    )
    assert message_time.utcoffset() == timedelta(0)

    messages = client.get(
        f"/api/v1/conversations/{conversation_id}/messages"
    )
    assert [message["role"] for message in messages.json()] == [
        "user",
        "assistant",
    ]

    follow_up = client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Come stai?"},
    )
    assert follow_up.status_code == 201
    assert "user: Ciao" in follow_up.json()["assistant_message"]["content"]
    assert "user: Come stai?" in follow_up.json()["assistant_message"]["content"]

    archived = client.post(
        f"/api/v1/conversations/{conversation_id}/archive"
    )
    assert archived.status_code == 200
    assert client.get("/api/v1/conversations").json() == []
    assert len(
        client.get(
            "/api/v1/conversations",
            params={"include_archived": "true"},
        ).json()
    ) == 1
    blocked_message = client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Non consentito"},
    )
    assert blocked_message.status_code == 409

    restored = client.post(
        f"/api/v1/conversations/{conversation_id}/restore"
    )
    assert restored.status_code == 200
    renamed = client.patch(
        f"/api/v1/conversations/{conversation_id}",
        json={"title": "Titolo aggiornato"},
    )
    assert renamed.json()["title"] == "Titolo aggiornato"


def test_persistent_memory_suggestions_expiry_and_ownership(
    client: TestClient,
) -> None:
    seed_text_document(
        client,
        "Nel progetto Alpha preferisco risposte concise. "
        "Messaggio di un altro utente.",
    )
    conversation = client.post(
        "/api/v1/conversations",
        json={"title": "Progetto Alpha"},
    ).json()
    conversation_id = conversation["id"]
    sent = client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Nel progetto Alpha preferisco risposte concise."},
    ).json()
    source_message_id = sent["user_message"]["id"]

    client.app.dependency_overrides[get_ai_provider] = SuggestingAIProvider
    suggestions_response = client.post(
        f"/api/v1/conversations/{conversation_id}/memory-suggestions"
    )
    assert suggestions_response.status_code == 200
    suggestion = suggestions_response.json()[0]
    assert suggestion["source_message_id"] == source_message_id
    assert suggestion["source_excerpt"].startswith("Nel progetto Alpha")

    accepted = client.post(
        "/api/v1/memories/from-suggestion",
        json={
            "conversation_id": conversation_id,
            "source_message_id": source_message_id,
            "category": suggestion["category"],
            "title": suggestion["title"],
            "content": suggestion["content"],
        },
    )
    assert accepted.status_code == 201
    memory = accepted.json()
    assert memory["source_type"] == "ai_suggestion"
    assert memory["source_conversation_id"] == conversation_id
    assert memory["source_conversation_title"] == "Progetto Alpha"
    assert memory["source_message_id"] == source_message_id
    created_at = datetime.fromisoformat(memory["created_at"].replace("Z", "+00:00"))
    expires_at = datetime.fromisoformat(memory["expires_at"].replace("Z", "+00:00"))
    assert timedelta(days=89) < expires_at - created_at < timedelta(days=91)

    old = datetime.now(UTC) - timedelta(days=100)
    expired = client.post(
        "/api/v1/memories",
        json={
            "category": "fact",
            "title": "Dato temporaneo",
            "content": "Questo dato è scaduto.",
            "valid_from": old.isoformat(),
            "expires_at": (old + timedelta(days=1)).isoformat(),
        },
    )
    assert expired.status_code == 201
    updated_expired = client.patch(
        f"/api/v1/memories/{expired.json()['id']}",
        json={"title": "Dato temporaneo aggiornato"},
    )
    assert updated_expired.status_code == 200
    invalid_expiry = client.patch(
        f"/api/v1/memories/{expired.json()['id']}",
        json={"expires_at": (old - timedelta(days=1)).isoformat()},
    )
    assert invalid_expiry.status_code == 422

    CapturingAIProvider.histories = []
    client.app.dependency_overrides[get_ai_provider] = CapturingAIProvider
    follow_up = client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Cosa ricordi del progetto?"},
    )
    assert follow_up.status_code == 201
    history = CapturingAIProvider.histories[0]
    assert history[0].role == "system"
    assert "L'utente preferisce risposte concise." in history[0].content
    assert "Questo dato è scaduto." not in history[0].content

    other_token = register_user(client, "other-memory@example.test")
    other_headers = {"Authorization": f"Bearer {other_token}"}
    assert client.get("/api/v1/memories", headers=other_headers).json() == []
    assert client.post(
        f"/api/v1/conversations/{conversation_id}/memory-suggestions",
        headers=other_headers,
    ).status_code == 404
    assert client.post(
        "/api/v1/memories/from-suggestion",
        headers=other_headers,
        json={
            "conversation_id": conversation_id,
            "source_message_id": source_message_id,
            "category": "project",
            "title": "Proposta non autorizzata",
            "content": "Non deve essere memorizzata per un altro account.",
        },
    ).status_code == 404
    assert (
        client.delete(
            f"/api/v1/memories/{memory['id']}",
            headers=other_headers,
        ).status_code
        == 404
    )

    other_conversation = client.post(
        "/api/v1/conversations",
        headers=other_headers,
        json={"title": "Chat privata"},
    ).json()
    CapturingAIProvider.histories = []
    other_chat = client.post(
        f"/api/v1/conversations/{other_conversation['id']}/messages",
        headers=other_headers,
        json={"content": "Messaggio di un altro utente."},
    )
    assert other_chat.status_code == 201
    other_history = CapturingAIProvider.histories[0]
    assert any(turn.role == "user" for turn in other_history)
    assert all(
        "L'utente preferisce risposte concise." not in turn.content
        for turn in other_history
    )

    client.app.dependency_overrides[get_ai_provider] = FakeAIProvider
    invalid_suggestions = client.post(
        f"/api/v1/conversations/{conversation_id}/memory-suggestions"
    )
    assert invalid_suggestions.status_code == 502
    assert "suggerimenti memoria non validi" in invalid_suggestions.json()["detail"]

    deleted = client.delete(f"/api/v1/memories/{memory['id']}")
    assert deleted.status_code == 204
    assert all(
        item["id"] != memory["id"]
        for item in client.get("/api/v1/memories").json()
    )


def test_missing_conversation_and_blank_message(client: TestClient) -> None:
    missing_response = client.get(
        "/api/v1/conversations/00000000-0000-0000-0000-000000000000"
    )
    assert missing_response.status_code == 404

    created = client.post(
        "/api/v1/conversations",
        json={"title": "Chat"},
    )
    blank_message = client.post(
        f"/api/v1/conversations/{created.json()['id']}/messages",
        json={"content": "   "},
    )
    assert blank_message.status_code == 422


def test_delete_conversation(client: TestClient) -> None:
    created = client.post(
        "/api/v1/conversations",
        json={"title": "Da eliminare"},
    )
    conversation_id = created.json()["id"]

    deleted = client.delete(f"/api/v1/conversations/{conversation_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/conversations/{conversation_id}").status_code == 404


def test_provider_rejects_public_ai_endpoint() -> None:
    provider = OpenAICompatibleProvider(
        base_url="https://api.openai.com/v1",
        model="gpt-4o-mini",
        api_key=SecretStr(""),
        timeout_seconds=1,
    )
    request = CompletionRequest(
        conversation_id=uuid4(),
        history=[],
    )

    with pytest.raises(AIProviderError) as error:
        provider.generate(request)

    assert error.value.status_code == 503


def test_provider_checks_local_model_availability(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_requests: list[httpx.Request] = []

    def handle_request(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        return httpx.Response(200, json={"data": [{"id": "local-model"}]})

    real_client = httpx.Client
    transport = httpx.MockTransport(handle_request)
    monkeypatch.setattr(
        openai_compatible.httpx,
        "Client",
        lambda **kwargs: real_client(transport=transport, **kwargs),
    )
    provider = OpenAICompatibleProvider(
        base_url="http://ollama:11434/v1",
        model="local-model",
        api_key=None,
        timeout_seconds=1,
    )
    provider.ensure_available()
    assert captured_requests[0].url.path == "/v1/models"

    unavailable = OpenAICompatibleProvider(
        base_url="http://ollama:11434/v1",
        model="missing-model",
        api_key=None,
        timeout_seconds=1,
    )
    with pytest.raises(AIProviderError, match="non è disponibile"):
        unavailable.ensure_available()


def test_local_provider_uses_chat_completions_with_bearer_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_requests: list[httpx.Request] = []

    def handle_request(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "Risposta Mistral"}}]},
        )

    real_client = httpx.Client
    transport = httpx.MockTransport(handle_request)
    monkeypatch.setattr(
        openai_compatible.httpx,
        "Client",
        lambda **kwargs: real_client(transport=transport, **kwargs),
    )
    provider = OpenAICompatibleProvider(
        base_url="http://ollama:11434/v1",
        model="local-model",
        api_key=SecretStr("test-mistral-key"),
        timeout_seconds=1,
    )

    result = provider.generate(
        CompletionRequest(
            conversation_id=uuid4(),
            history=[{"role": "user", "content": "Ciao"}],
        )
    )

    assert result.content == "Risposta Mistral"
    assert captured_requests[0].url.path == "/v1/chat/completions"
    assert captured_requests[0].headers["Authorization"] == (
        "Bearer test-mistral-key"
    )


def test_ai_provider_factory_uses_ollama_by_default(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "ai_api_mode", "ollama")
    session_generator = client.app.dependency_overrides[get_db]()
    db = next(session_generator)
    try:
        provider = get_ai_provider(db)
    finally:
        session_generator.close()

    assert isinstance(provider, OllamaProvider)


def test_provider_never_connects_to_public_ai_provider_without_key() -> None:
    provider = OpenAICompatibleProvider(
        base_url="https://api.mistral.ai/v1",
        model="mistral-large-latest",
        api_key=None,
        timeout_seconds=1,
    )
    with pytest.raises(AIProviderError) as error:
        provider.generate(CompletionRequest(conversation_id=uuid4(), history=[]))

    assert error.value.status_code == 503


def test_mistral_api_client_sends_bearer_auth_and_handles_provider_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_requests: list[httpx.Request] = []

    def handle_request(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        return httpx.Response(200, json={"data": []})

    real_client = httpx.AsyncClient
    transport = httpx.MockTransport(handle_request)
    monkeypatch.setattr(
        "backend.app.ai.mistral.httpx.AsyncClient",
        lambda **kwargs: real_client(transport=transport, **kwargs),
    )
    provider = MistralAPIClient(
        base_url="https://api.mistral.ai/v1",
        api_key=SecretStr("test-mistral-key"),
        timeout_seconds=1,
    )

    result = asyncio.run(provider.request("GET", "models"))

    assert result == {"data": []}
    assert captured_requests[0].url.path == "/v1/models"
    assert captured_requests[0].headers["Authorization"] == (
        "Bearer test-mistral-key"
    )


def test_provider_sends_history_and_parses_completion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_requests: list[httpx.Request] = []
    client_timeouts: list[float] = []

    def handle_request(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "  Ciao!  "}}]},
        )

    real_client = httpx.Client
    transport = httpx.MockTransport(handle_request)

    def create_client(**kwargs):
        client_timeouts.append(kwargs["timeout"])
        return real_client(transport=transport, **kwargs)

    monkeypatch.setattr(
        openai_compatible.httpx,
        "Client",
        create_client,
    )
    provider = OpenAICompatibleProvider(
        base_url="http://ollama:11434/v1",
        model="test-model",
        api_key=None,
        timeout_seconds=1,
    )
    request = CompletionRequest(
        conversation_id=uuid4(),
        timeout_seconds=20,
        history=[
            {"role": "user", "content": "Ciao"},
            {"role": "assistant", "content": "Salve"},
            {"role": "user", "content": "Come stai?"},
        ],
    )

    result = provider.generate(request)

    assert result.content == "Ciao!"
    assert len(captured_requests) == 1
    assert client_timeouts == [20]
    assert captured_requests[0].url.path == "/v1/chat/completions"
    payload = json.loads(captured_requests[0].content)
    assert payload["model"] == "test-model"
    assert payload["messages"] == [
        {"role": "user", "content": "Ciao"},
        {"role": "assistant", "content": "Salve"},
        {"role": "user", "content": "Come stai?"},
    ]


def test_ollama_provider_uses_native_chat_and_disables_thinking(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_requests: list[httpx.Request] = []
    client_timeouts: list[float] = []

    def handle_request(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        if request.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={"models": [{"name": "qwen3.5:0.8b"}]},
            )
        return httpx.Response(
            200,
            json={
                "message": {
                    "role": "assistant",
                    "content": "Risposta grounded.",
                    "thinking": "",
                },
                "done": True,
            },
        )

    real_client = httpx.Client
    transport = httpx.MockTransport(handle_request)

    def create_client(**kwargs):
        client_timeouts.append(kwargs["timeout"])
        return real_client(transport=transport, **kwargs)

    monkeypatch.setattr(
        ollama.httpx,
        "Client",
        create_client,
    )
    provider = OllamaProvider(
        base_url="http://ollama:11434/v1",
        model="qwen3.5:0.8b",
        timeout_seconds=1,
    )

    provider.ensure_available()
    result = provider.generate(
        CompletionRequest(
            conversation_id=uuid4(),
            timeout_seconds=20,
            history=[{"role": "user", "content": "Cosa dice il documento?"}],
        )
    )

    assert result.content == "Risposta grounded."
    assert client_timeouts == [1, 20]
    assert [request.url.path for request in captured_requests] == [
        "/api/tags",
        "/api/chat",
    ]
    payload = json.loads(captured_requests[1].content)
    assert payload["think"] is False
    assert payload["stream"] is False
    assert payload["messages"] == [
        {"role": "user", "content": "Cosa dice il documento?"}
    ]


def test_provider_failure_does_not_save_partial_message(
    client: TestClient,
) -> None:
    seed_text_document(client, "Ciao.")
    client.app.dependency_overrides[get_ai_provider] = FailingAIProvider
    created = client.post(
        "/api/v1/conversations",
        json={"title": "Chat con errore AI"},
    )
    conversation_id = created.json()["id"]

    failed = client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Ciao"},
    )

    assert failed.status_code == 502
    assert failed.json()["detail"] == "Provider non disponibile."
    assert client.get(
        f"/api/v1/conversations/{conversation_id}/messages"
    ).json() == []


def test_authentication_and_conversation_isolation(client: TestClient) -> None:
    conversation = client.post(
        "/api/v1/conversations",
        json={"title": "Privata"},
    ).json()
    anonymous = TestClient(client.app)
    assert anonymous.get("/api/v1/conversations").status_code == 401

    other_token = register_user(client, "other@example.test")
    client.headers["Authorization"] = f"Bearer {other_token}"
    assert client.get("/api/v1/conversations").json() == []
    assert (
        client.get(
            f"/api/v1/conversations/{conversation['id']}"
        ).status_code
        == 404
    )


def test_user_can_update_own_profile_and_password(client: TestClient) -> None:
    updated_profile = client.patch(
        "/api/v1/auth/me",
        json={"display_name": "Nome aggiornato"},
    )
    assert updated_profile.status_code == 200
    assert updated_profile.json()["email"] == "primary@example.test"
    assert updated_profile.json()["display_name"] == "Nome aggiornato"

    incorrect_current_password = client.put(
        "/api/v1/auth/me/password",
        json={
            "current_password": "wrong-password",
            "new_password": "nuova-password-456",
        },
    )
    assert incorrect_current_password.status_code == 400

    changed_password = client.put(
        "/api/v1/auth/me/password",
        json={
            "current_password": "test-password-123",
            "new_password": "nuova-password-456",
        },
    )
    assert changed_password.status_code == 204
    assert client.post(
        "/api/v1/auth/login",
        json={
            "email": "primary@example.test",
            "password": "test-password-123",
        },
    ).status_code == 401

    login_with_new_password = client.post(
        "/api/v1/auth/login",
        json={
            "email": "primary@example.test",
            "password": "nuova-password-456",
        },
    )
    assert login_with_new_password.status_code == 200
    assert login_with_new_password.json()["user"]["display_name"] == (
        "Nome aggiornato"
    )


def test_content_manager_can_only_read_flagged_history(
    client: TestClient,
) -> None:
    seed_text_document(client, "Messaggio da segnalare.")
    conversation = client.post(
        "/api/v1/conversations",
        json={"title": "Segnalata"},
    ).json()
    sent = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"content": "Messaggio da segnalare"},
    ).json()
    message_id = sent["assistant_message"]["id"]
    unflagged = client.post(
        "/api/v1/conversations",
        json={"title": "Non segnalata"},
    ).json()
    manager_token = register_user(client, "manager@example.test")
    assign_role(client, "manager@example.test", "content_manager")
    manager_headers = {"Authorization": f"Bearer {manager_token}"}

    assert client.get(
        "/api/v1/content/documents",
        headers=manager_headers,
    ).status_code == 200
    document = client.post(
        "/api/v1/content/documents",
        headers=manager_headers,
        json={
            "title": "Documento",
            "category": "manuale",
            "source_name": "manuale.txt",
            "content": "Contenuto",
        },
    )
    assert document.status_code == 201
    document_id = document.json()["id"]
    updated_document = client.patch(
        f"/api/v1/content/documents/{document_id}",
        headers=manager_headers,
        json={"title": "Documento aggiornato"},
    )
    assert updated_document.status_code == 200
    assert updated_document.json()["version"] == 2
    revisions = client.get(
        f"/api/v1/content/documents/{document_id}/revisions",
        headers=manager_headers,
    )
    assert revisions.status_code == 200
    assert revisions.json()[0]["title"] == "Documento"
    revoked_document = client.post(
        f"/api/v1/content/documents/{document_id}/revoke",
        headers=manager_headers,
    )
    assert revoked_document.json()["status"] == "revoked"
    remaining_documents = client.get(
        "/api/v1/content/documents",
        headers=manager_headers,
    ).json()
    assert all(item["id"] != document_id for item in remaining_documents)

    report = client.post(
        f"/api/v1/messages/{message_id}/reports",
        json={"category": "inappropriate", "details": "Verificare"},
    )
    assert report.status_code == 201
    flagged_history = client.get(
        f"/api/v1/content/flagged-conversations/{conversation['id']}/messages",
        headers=manager_headers,
    )
    assert flagged_history.status_code == 200
    assert len(flagged_history.json()) == 2
    not_flagged = client.get(
        f"/api/v1/content/flagged-conversations/{unflagged['id']}/messages",
        headers=manager_headers,
    )
    assert not_flagged.status_code == 404
    assert client.get(
        "/api/v1/conversations",
        headers=manager_headers,
    ).json() == []


def test_document_upload_indexing_download_and_rag_citation(
    client: TestClient,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "document_storage_dir", tmp_path / "documents")
    assign_role(client, "primary@example.test", "content_manager")
    category = client.post(
        "/api/v1/categories",
        json={"name": "Procedure", "description": "Documenti operativi"},
    )
    assert category.status_code == 201

    content = (
        "La procedura per i certificati richiede di verificare la data "
        "di rilascio e conservare la copia nel registro."
    ).encode()
    uploaded = client.post(
        "/api/v1/documents",
        files={"file": ("procedura.txt", content, "text/plain")},
        data={
            "title": "Procedura certificati",
            "description": "Regole di rilascio",
            "category_ids": category.json()["id"],
            "tags": '["operazioni", "certificati"]',
        },
    )
    assert uploaded.status_code == 202
    upload_response = uploaded.json()
    assert upload_response["processing_status"] in {"uploaded", "processing"}
    assert upload_response["size_bytes"] == len(content)
    document = client.get(
        f"/api/v1/documents/{upload_response['id']}"
    ).json()
    assert document["processing_status"] == "ready"
    assert document["categories"][0]["name"] == "Procedure"

    detail = client.get(f"/api/v1/documents/{document['id']}")
    assert detail.status_code == 200
    downloaded = client.get(
        f"/api/v1/documents/{document['id']}/content"
    )
    assert downloaded.status_code == 200
    assert downloaded.content == content

    replacement_content = (
        "La procedura per i certificati richiede di verificare la data "
        "di rilascio, conservare la copia e annotare il responsabile."
    ).encode()
    replaced = client.put(
        f"/api/v1/documents/{document['id']}/file",
        files={
            "file": (
                "procedura-aggiornata.txt",
                replacement_content,
                "text/plain",
            )
        },
    )
    assert replaced.status_code == 202
    assert replaced.json()["original_name"] == "procedura-aggiornata.txt"
    assert client.get(
        f"/api/v1/documents/{document['id']}"
    ).json()["processing_status"] == "ready"
    replaced_download = client.get(
        f"/api/v1/documents/{document['id']}/content"
    )
    assert replaced_download.status_code == 200
    assert replaced_download.content == replacement_content
    assert len(list((tmp_path / "documents").glob("*"))) == 1

    CapturingAIProvider.histories = []
    client.app.dependency_overrides[get_ai_provider] = CapturingAIProvider
    conversation = client.post(
        "/api/v1/conversations",
        json={"title": "Ricerca certificati"},
    ).json()
    answer = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"content": "Qual è la procedura per i certificati?"},
    )
    assert answer.status_code == 201
    assistant_message = answer.json()["assistant_message"]
    assert assistant_message["content"] == "Risposta acquisita."
    assert assistant_message["citations"][0]["source_id"] == document["id"]
    assert assistant_message["citations"][0]["location"] == "Riga 1"
    assert "dato non attendibile" in CapturingAIProvider.histories[0][0].content

    filtered = client.get(
        "/api/v1/documents",
        params={"category_id": category.json()["id"], "processing_status": "ready"},
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["id"] == document["id"]

    updated = client.patch(
        f"/api/v1/documents/{document['id']}",
        json={"title": "Procedura certificati aggiornata"},
    )
    assert updated.status_code == 200
    searched = client.get(
        "/api/v1/documents",
        params={"search": "aggiornata"},
    )
    assert searched.json()["items"][0]["title"] == (
        "Procedura certificati aggiornata"
    )

    reindexed = client.post(
        f"/api/v1/documents/{document['id']}/reindex"
    )
    assert reindexed.status_code == 202
    assert client.get(
        f"/api/v1/documents/{document['id']}"
    ).json()["processing_status"] == "ready"

    storage_files = list((tmp_path / "documents").glob("*"))
    assert len(storage_files) == 1
    deleted = client.delete(f"/api/v1/documents/{document['id']}")
    assert deleted.status_code == 204
    assert not storage_files[0].exists()
    assert client.get(f"/api/v1/documents/{document['id']}").status_code == 404


def test_category_management_preserves_and_reassigns_documents(
    client: TestClient,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "document_storage_dir", tmp_path / "documents")
    assign_role(client, "primary@example.test", "content_manager")
    first_category = client.post(
        "/api/v1/categories",
        json={"name": "Categoria uno"},
    ).json()
    second_category = client.post(
        "/api/v1/categories",
        json={"name": "Categoria due"},
    ).json()

    multi_category_upload = client.post(
        "/api/v1/documents",
        files={"file": ("multi.txt", b"Documento condiviso.", "text/plain")},
        data={
            "category_ids": [
                first_category["id"],
                second_category["id"],
            ]
        },
    )
    single_category_upload = client.post(
        "/api/v1/documents",
        files={"file": ("single.txt", b"Documento singolo.", "text/plain")},
        data={"category_ids": second_category["id"]},
    )
    assert multi_category_upload.status_code == 202
    assert single_category_upload.status_code == 202
    multi_document_id = multi_category_upload.json()["id"]
    single_document_id = single_category_upload.json()["id"]

    renamed = client.patch(
        f"/api/v1/categories/{second_category['id']}",
        json={"name": "Categoria rinominata"},
    )
    assert renamed.status_code == 200
    renamed_search = client.get(
        "/api/v1/documents",
        params={"search": "Categoria rinominata"},
    )
    assert single_document_id in {
        document["id"] for document in renamed_search.json()["items"]
    }

    deleted = client.delete(
        f"/api/v1/categories/{first_category['id']}"
    )
    assert deleted.status_code == 204
    multi_document = client.get(
        f"/api/v1/documents/{multi_document_id}"
    ).json()
    assert [category["name"] for category in multi_document["categories"]] == [
        "Categoria rinominata"
    ]

    renamed_category_deleted = client.delete(
        f"/api/v1/categories/{second_category['id']}"
    )
    assert renamed_category_deleted.status_code == 204
    for document_id in (multi_document_id, single_document_id):
        document = client.get(f"/api/v1/documents/{document_id}").json()
        assert [category["name"] for category in document["categories"]] == [
            "Senza categoria"
        ]

    default_category = next(
        category
        for category in client.get("/api/v1/categories").json()
        if category["name"] == "Senza categoria"
    )
    assert client.patch(
        f"/api/v1/categories/{default_category['id']}",
        json={"name": "Rinominata"},
    ).status_code == 409
    assert client.delete(
        f"/api/v1/categories/{default_category['id']}"
    ).status_code == 409


def test_chat_calls_provider_without_sources_and_omits_citations(
    client: TestClient,
) -> None:
    CapturingAIProvider.histories = []
    client.app.dependency_overrides[get_ai_provider] = CapturingAIProvider
    conversation = client.post(
        "/api/v1/conversations",
        json={"title": "Domanda senza fonti"},
    ).json()
    result = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"content": "Descrivi la fotosintesi quantistica."},
    )

    assert result.status_code == 201
    assert result.json()["assistant_message"]["content"] == "Risposta acquisita."
    assert result.json()["assistant_message"]["citations"] == []
    assert len(CapturingAIProvider.histories) == 1
    history = CapturingAIProvider.histories[0]
    assert history[0].role == "system"
    assert "conoscenza generale" in history[0].content
    assert "inventare citazioni" in history[0].content
    assert history[-1].role == "user"
    assert history[-1].content == "Descrivi la fotosintesi quantistica."


def test_first_message_generates_a_conversation_title(client: TestClient) -> None:
    TitleGeneratingAIProvider.requests = []
    TitleGeneratingAIProvider.title_content = "Analisi del catalogo prodotti"
    TitleGeneratingAIProvider.fail_title_generation = False
    client.app.dependency_overrides[get_ai_provider] = TitleGeneratingAIProvider
    conversation = client.post(
        "/api/v1/conversations",
        json={"title": "Nuova conversazione"},
    ).json()

    result = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"content": "Confronta i prodotti per fascia di prezzo."},
    )

    assert result.status_code == 201
    assert client.get(
        f"/api/v1/conversations/{conversation['id']}"
    ).json()["title"] == "Analisi del catalogo prodotti"
    assert len(TitleGeneratingAIProvider.requests) == 2
    title_request = TitleGeneratingAIProvider.requests[1]
    assert title_request.timeout_seconds == 20
    assert title_request.history[-1].content == (
        "Confronta i prodotti per fascia di prezzo."
    )


def test_failed_title_generation_keeps_default_conversation_title(
    client: TestClient,
) -> None:
    TitleGeneratingAIProvider.requests = []
    TitleGeneratingAIProvider.fail_title_generation = True
    client.app.dependency_overrides[get_ai_provider] = TitleGeneratingAIProvider
    conversation = client.post(
        "/api/v1/conversations",
        json={"title": "Nuova conversazione"},
    ).json()

    result = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"content": "Analizza il catalogo dei prodotti."},
    )

    assert result.status_code == 201
    assert client.get(
        f"/api/v1/conversations/{conversation['id']}"
    ).json()["title"] == "Nuova conversazione"


def test_slow_title_generation_keeps_default_conversation_title(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    TitleGeneratingAIProvider.requests = []
    TitleGeneratingAIProvider.title_content = "Analisi dei prodotti"
    TitleGeneratingAIProvider.fail_title_generation = False
    client.app.dependency_overrides[get_ai_provider] = TitleGeneratingAIProvider
    times = iter((0.0, 20.1))
    monkeypatch.setattr(
        "backend.app.services.chat_service.monotonic",
        lambda: next(times),
    )
    conversation = client.post(
        "/api/v1/conversations",
        json={"title": "Nuova conversazione"},
    ).json()

    result = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"content": "Confronta i prodotti."},
    )

    assert result.status_code == 201
    assert client.get(
        f"/api/v1/conversations/{conversation['id']}"
    ).json()["title"] == "Nuova conversazione"


def test_uninformative_title_keeps_default_conversation_title(
    client: TestClient,
) -> None:
    TitleGeneratingAIProvider.requests = []
    TitleGeneratingAIProvider.title_content = "Nuova conversazione"
    TitleGeneratingAIProvider.fail_title_generation = False
    client.app.dependency_overrides[get_ai_provider] = TitleGeneratingAIProvider
    conversation = client.post(
        "/api/v1/conversations",
        json={"title": "Nuova conversazione"},
    ).json()

    result = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"content": "Ciao."},
    )

    assert result.status_code == 201
    assert client.get(
        f"/api/v1/conversations/{conversation['id']}"
    ).json()["title"] == "Nuova conversazione"


def test_chat_uses_xlsx_attachment_for_generic_file_question(
    client: TestClient,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "document_storage_dir", tmp_path / "documents")
    CapturingAIProvider.histories = []
    client.app.dependency_overrides[get_ai_provider] = CapturingAIProvider
    conversation = client.post(
        "/api/v1/conversations",
        json={"title": "Analisi prodotti"},
    ).json()

    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Prodotti"
    worksheet.append(["Prodotto", "Prezzo"])
    worksheet.append(["Tè verde", 4.5])
    workbook_buffer = BytesIO()
    workbook.save(workbook_buffer)
    workbook.close()

    uploaded = client.post(
        f"/api/v1/conversations/{conversation['id']}/attachments",
        files={
            "file": (
                "prodotti.xlsx",
                workbook_buffer.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert uploaded.status_code == 202
    attachment_id = uploaded.json()["id"]

    result = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"content": "Riassumi il file allegato."},
    )

    assert result.status_code == 201
    assert result.json()["assistant_message"]["citations"][0]["source_id"] == (
        attachment_id
    )
    system_context = CapturingAIProvider.histories[0][0]
    assert system_context.role == "system"
    assert "Tè verde" in system_context.content
    assert "4.5" in system_context.content


def test_chat_receives_full_content_of_a_small_attached_document(
    client: TestClient,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "document_storage_dir", tmp_path / "documents")
    CapturingAIProvider.histories = []
    client.app.dependency_overrides[get_ai_provider] = CapturingAIProvider
    conversation = client.post(
        "/api/v1/conversations",
        json={"title": "Analisi documento lungo"},
    ).json()
    content = f"Inizio documento. {'dato ' * 1400}coda-documento-completa"

    uploaded = client.post(
        f"/api/v1/conversations/{conversation['id']}/attachments",
        files={"file": ("relazione.txt", content.encode(), "text/plain")},
    )
    assert uploaded.status_code == 202

    result = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"content": "Riassumi il file allegato."},
    )

    assert result.status_code == 201
    system_context = CapturingAIProvider.histories[0][0]
    assert "Inizio documento." in system_context.content
    assert "coda-documento-completa" in system_context.content
    assert result.json()["assistant_message"]["citations"][0]["location"] == (
        "Documento completo"
    )


def test_chat_receives_full_content_of_a_retrieved_shared_document(
    client: TestClient,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "document_storage_dir", tmp_path / "documents")
    assign_role(client, "primary@example.test", "content_manager")
    CapturingAIProvider.histories = []
    client.app.dependency_overrides[get_ai_provider] = CapturingAIProvider
    content = (
        "Il prodotto Alpha ha prezzo 42. "
        + "dato generico " * 450
        + "CODA_COMPLETA_UNICA"
    )
    uploaded = client.post(
        "/api/v1/documents",
        files={"file": ("catalogo.txt", content.encode(), "text/plain")},
    )
    assert uploaded.status_code == 202
    document = client.get(
        f"/api/v1/documents/{uploaded.json()['id']}"
    ).json()
    assert document["processing_status"] == "ready"

    conversation = client.post(
        "/api/v1/conversations",
        json={"title": "Analisi catalogo"},
    ).json()
    result = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"content": "Quanto costa il prodotto Alpha?"},
    )

    assert result.status_code == 201
    system_context = CapturingAIProvider.histories[0][0].content
    assert "Il prodotto Alpha ha prezzo 42." in system_context
    assert "CODA_COMPLETA_UNICA" in system_context


def test_chat_receives_full_content_of_an_explicitly_selected_document(
    client: TestClient,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "document_storage_dir", tmp_path / "documents")
    assign_role(client, "primary@example.test", "content_manager")
    CapturingAIProvider.histories = []
    client.app.dependency_overrides[get_ai_provider] = CapturingAIProvider
    content = "Inizio. " + "nota " * 120 + "FINE_DATI_NON_NELLA_DOMANDA"
    uploaded = client.post(
        "/api/v1/documents",
        files={"file": ("relazione.txt", content.encode(), "text/plain")},
    )
    assert uploaded.status_code == 202
    document = client.get(
        f"/api/v1/documents/{uploaded.json()['id']}"
    ).json()
    assert document["processing_status"] == "ready"

    conversation = client.post(
        "/api/v1/conversations",
        json={"title": "Analisi relazione"},
    ).json()
    result = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={
            "content": "Sviluppa una conclusione ragionata.",
            "document_ids": [document["id"]],
        },
    )

    assert result.status_code == 201
    system_context = CapturingAIProvider.histories[0][0].content
    assert "FINE_DATI_NON_NELLA_DOMANDA" in system_context
    assert result.json()["assistant_message"]["citations"][0]["location"] == (
        "Documento completo"
    )


def test_chat_rejects_full_document_context_over_budget_without_truncating(
    client: TestClient,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "document_storage_dir", tmp_path / "documents")
    monkeypatch.setattr(settings, "ai_context_characters", 1000)
    assign_role(client, "primary@example.test", "content_manager")
    CapturingAIProvider.histories = []
    client.app.dependency_overrides[get_ai_provider] = CapturingAIProvider
    content = "Il prodotto Alpha ha prezzo 42. " + "dato " * 400
    uploaded = client.post(
        "/api/v1/documents",
        files={"file": ("catalogo.txt", content.encode(), "text/plain")},
    )
    assert uploaded.status_code == 202

    conversation = client.post(
        "/api/v1/conversations",
        json={"title": "Analisi catalogo"},
    ).json()
    result = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"content": "Quanto costa il prodotto Alpha?"},
    )

    assert result.status_code == 413
    assert "non è stato inviato testo parziale" in result.json()["detail"]
    assert CapturingAIProvider.histories == []


def test_chat_attachment_upload_rejects_files_over_the_byte_limit(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "max_upload_size_bytes", 4)
    conversation = client.post(
        "/api/v1/conversations",
        json={"title": "Limite upload"},
    ).json()

    uploaded = client.post(
        f"/api/v1/conversations/{conversation['id']}/attachments",
        files={"file": ("dati.txt", b"12345", "text/plain")},
    )

    assert uploaded.status_code == 413
    assert "limite configurato" in uploaded.json()["detail"]


def test_document_upload_rejects_bad_file_and_user_role(
    client: TestClient,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "document_storage_dir", tmp_path / "documents")
    invalid = client.post(
        "/api/v1/documents",
        files={"file": ("wrong.pdf", b"not a pdf", "application/pdf")},
    )
    assert invalid.status_code == 403

    assign_role(client, "primary@example.test", "content_manager")
    invalid = client.post(
        "/api/v1/documents",
        files={"file": ("wrong.pdf", b"not a pdf", "application/pdf")},
    )
    assert invalid.status_code == 400
    storage_dir = tmp_path / "documents"
    assert not storage_dir.exists() or list(storage_dir.glob("*")) == []


def test_chat_attachments_are_scoped_indexed_and_downloadable(
    client: TestClient,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "document_storage_dir", tmp_path / "documents")
    CapturingAIProvider.histories = []
    client.app.dependency_overrides[get_ai_provider] = CapturingAIProvider
    conversation = client.post(
        "/api/v1/conversations",
        json={"title": "Chat con allegato"},
    ).json()
    conversation_id = conversation["id"]
    content = (
        "Il protocollo Alfa prevede tre fasi: verificare il codice, "
        "salvare il registro e inviare conferma."
    ).encode()

    uploaded = client.post(
        f"/api/v1/conversations/{conversation_id}/attachments",
        files={"file": ("protocollo.txt", content, "text/plain")},
    )
    assert uploaded.status_code == 202
    attachment = uploaded.json()
    assert attachment["original_name"] == "protocollo.txt"

    listed = client.get(
        f"/api/v1/conversations/{conversation_id}/attachments"
    )
    assert [item["id"] for item in listed.json()] == [attachment["id"]]
    assert listed.json()[0]["processing_status"] == "ready"
    downloaded = client.get(
        f"/api/v1/conversations/{conversation_id}/attachments/"
        f"{attachment['id']}/content"
    )
    assert downloaded.status_code == 200
    assert downloaded.content == content
    assert client.get(
        "/api/v1/documents",
        params={"search": "protocollo"},
    ).json()["total"] == 0
    assert client.get(
        f"/api/v1/documents/{attachment['id']}"
    ).status_code == 404

    answer = client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Quali fasi prevede il protocollo Alfa?"},
    )
    assert answer.status_code == 201
    citation = answer.json()["assistant_message"]["citations"][0]
    assert citation["source_id"] == attachment["id"]
    assert citation["url"] == (
        f"/api/v1/conversations/{conversation_id}/attachments/"
        f"{attachment['id']}/content"
    )
    assert len(CapturingAIProvider.histories) == 1

    other_token = register_user(client, "other-chat@example.test")
    client.headers["Authorization"] = f"Bearer {other_token}"
    other_conversation = client.post(
        "/api/v1/conversations",
        json={"title": "Chat senza allegato"},
    ).json()
    assert client.get(
        f"/api/v1/conversations/{conversation_id}/attachments"
    ).status_code == 404
    CapturingAIProvider.histories = []
    unrelated_answer = client.post(
        f"/api/v1/conversations/{other_conversation['id']}/messages",
        json={"content": "Quali fasi prevede il protocollo Alfa?"},
    )
    assert unrelated_answer.status_code == 201
    assert unrelated_answer.json()["assistant_message"]["citations"] == []
    assert len(CapturingAIProvider.histories) == 1
    unrelated_history = CapturingAIProvider.histories[0]
    assert all(
        "verificare il codice" not in turn.content
        for turn in unrelated_history
    )

    primary_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "primary@example.test",
            "password": "test-password-123",
        },
    )
    client.headers["Authorization"] = (
        f"Bearer {primary_login.json()['access_token']}"
    )
    storage_path = next((tmp_path / "documents").glob("*"))
    deleted = client.delete(
        f"/api/v1/conversations/{conversation_id}/attachments/"
        f"{attachment['id']}"
    )
    assert deleted.status_code == 204
    assert not storage_path.exists()

    recreated_attachment = client.post(
        f"/api/v1/conversations/{conversation_id}/attachments",
        files={"file": ("protocollo.txt", content, "text/plain")},
    )
    assert recreated_attachment.status_code == 202
    remaining_storage = list((tmp_path / "documents").glob("*"))
    assert len(remaining_storage) == 1
    deleted_conversation = client.delete(
        f"/api/v1/conversations/{conversation_id}"
    )
    assert deleted_conversation.status_code == 204
    assert not remaining_storage[0].exists()


def test_moderator_reviews_reports_and_feedback_is_recorded(
    client: TestClient,
) -> None:
    seed_text_document(client, "Ciao.")
    conversation = client.post(
        "/api/v1/conversations",
        json={"title": "Da moderare"},
    ).json()
    sent = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"content": "Ciao"},
    ).json()
    assistant_id = sent["assistant_message"]["id"]

    feedback = client.put(
        f"/api/v1/messages/{assistant_id}/feedback",
        json={"rating": 5, "comment": "Utile"},
    )
    assert feedback.status_code == 200
    report = client.post(
        f"/api/v1/messages/{assistant_id}/reports",
        json={"category": "quality"},
    )
    assert report.status_code == 201
    moderator_token = register_user(client, "moderator@example.test")
    assign_role(client, "moderator@example.test", "moderator")
    headers = {"Authorization": f"Bearer {moderator_token}"}

    reports = client.get("/api/v1/moderation/reports", headers=headers)
    assert reports.status_code == 200
    assert reports.json()[0]["id"] == report.json()["id"]
    history = client.get(
        f"/api/v1/moderation/reports/{report.json()['id']}/history",
        headers=headers,
    )
    assert history.status_code == 200
    reviewed = client.patch(
        f"/api/v1/moderation/reports/{report.json()['id']}",
        headers=headers,
        json={"status": "resolved", "resolution": "Verificata"},
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["status"] == "resolved"


def test_admin_manages_roles_settings_and_audit(client: TestClient) -> None:
    seed_text_document(client, "Messaggio registrato.")
    conversation = client.post(
        "/api/v1/conversations",
        json={"title": "Audit AI"},
    ).json()
    client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"content": "Messaggio registrato"},
    )
    user_token = register_user(client, "target@example.test")
    target_user = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {user_token}"},
    ).json()
    assign_role(client, "primary@example.test", "administrator")
    admin_token = client.post(
        "/api/v1/auth/login",
        json={
            "email": "primary@example.test",
            "password": "test-password-123",
        },
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {admin_token}"}

    created_user = client.post(
        "/api/v1/admin/users",
        headers=headers,
        json={
            "email": "created-by-admin@example.test",
            "display_name": "Created by admin",
            "password": "secure-password-123",
        },
    )
    assert created_user.status_code == 201
    assert created_user.json()["role"] == "user"
    duplicate_user = client.post(
        "/api/v1/admin/users",
        headers=headers,
        json={
            "email": "created-by-admin@example.test",
            "display_name": "Duplicate account",
            "password": "secure-password-123",
        },
    )
    assert duplicate_user.status_code == 409

    admin_id = client.get("/api/v1/auth/me", headers=headers).json()["id"]
    cannot_demote_last_admin = client.patch(
        f"/api/v1/admin/users/{admin_id}",
        headers=headers,
        json={"role": "user"},
    )
    assert cannot_demote_last_admin.status_code == 409

    transferred = client.patch(
        f"/api/v1/admin/conversations/{conversation['id']}/owner",
        headers=headers,
        json={"owner_user_id": target_user["id"]},
    )
    assert transferred.status_code == 200
    assert transferred.json()["owner_user_id"] == target_user["id"]
    assert any(
        item["id"] == conversation["id"]
        for item in client.get(
            "/api/v1/conversations",
            headers={"Authorization": f"Bearer {user_token}"},
        ).json()
    )

    changed = client.patch(
        f"/api/v1/admin/users/{target_user['id']}",
        headers=headers,
        json={"role": "content_manager"},
    )
    assert changed.status_code == 200
    assert changed.json()["role"] == "content_manager"
    settings_response = client.patch(
        "/api/v1/admin/settings",
        headers=headers,
        json={"ai_model": "local-model", "history_retention_days": 60},
    )
    assert settings_response.status_code == 200
    assert settings_response.json()["ai_model"] == "local-model"
    assert settings_response.json()["history_retention_days"] == 60
    audit_logs = client.get("/api/v1/admin/audit-logs", headers=headers)
    assert audit_logs.status_code == 200
    assert any(
        event["action"] == "ai.response_generated"
        and event["actor_type"] == "system"
        for event in audit_logs.json()
    )


def test_public_registration_cannot_assign_privileged_role(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "not-admin@example.test",
            "display_name": "Not admin",
            "password": "secure-password-123",
            "role": "administrator",
        },
    )
    assert response.status_code == 201
    assert response.json()["role"] == "user"


def test_bootstrap_admin_is_created_without_plaintext_password(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "bootstrap_admin_email", "admin@example.test")
    monkeypatch.setattr(
        settings,
        "bootstrap_admin_password",
        SecretStr("secure-admin-password-123"),
    )
    db_override = client.app.dependency_overrides[get_db]
    session_generator = db_override()
    db = next(session_generator)
    try:
        create_bootstrap_admin(db)
        admin = db.query(User).filter(User.email == "admin@example.test").one()
        assert admin.role == "administrator"
        assert admin.password_hash != "secure-admin-password-123"
    finally:
        session_generator.close()

    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "admin@example.test",
            "password": "secure-admin-password-123",
        },
    )
    assert login.status_code == 200