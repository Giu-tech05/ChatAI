from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi

from .infrastructure.api_errors import (
    APIErrorResponse,
    ERROR_CODES,
    configure_api_errors,
)
from .infrastructure.database import SessionLocal
from .infrastructure.migrations import upgrade_database
from .infrastructure.settings import settings
from .routers.admin import router as admin_router
from .routers.auth import router as auth_router
from .routers.categories import router as categories_router
from .routers.content import router as content_router
from .routers.conversation_attachments import router as conversation_attachments_router
from .routers.documents import router as documents_router
from .routers.memory import router as memory_router
from .routers.moderation import (
    moderation_router,
    report_router,
)
from .routers.routes import api_router, health_router
from .routers.token_usage import router as token_usage_router
from .services.bootstrap import create_bootstrap_admin
from .services.test_data import seed_test_data


def create_app(*, initialize_database: bool = True) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
        if initialize_database:
            upgrade_database()
            with SessionLocal() as db:
                create_bootstrap_admin(db)
                if settings.seed_test_data:
                    seed_test_data(db)
        yield

    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )
    configure_api_errors(application)
    application.include_router(health_router)
    application.include_router(token_usage_router)
    application.include_router(auth_router, prefix="/api/v1")
    application.include_router(api_router, prefix="/api/v1")
    application.include_router(admin_router, prefix="/api/v1")
    application.include_router(content_router, prefix="/api/v1")
    application.include_router(
        conversation_attachments_router,
        prefix="/api/v1",
    )
    application.include_router(categories_router, prefix="/api/v1")
    application.include_router(documents_router, prefix="/api/v1")
    application.include_router(memory_router, prefix="/api/v1")
    application.include_router(report_router, prefix="/api/v1")
    application.include_router(moderation_router, prefix="/api/v1")

    def custom_openapi() -> dict:
        if application.openapi_schema:
            return application.openapi_schema

        schema = get_openapi(
            title=application.title,
            version=application.version,
            routes=application.routes,
        )
        schema.setdefault("components", {}).setdefault("schemas", {})[
            "APIErrorResponse"
        ] = APIErrorResponse.model_json_schema()
        error_reference = {
            "content": {
                "application/json": {
                    "schema": {"$ref": "#/components/schemas/APIErrorResponse"}
                }
            }
        }
        for path_item in schema["paths"].values():
            for method, operation in path_item.items():
                if method not in {
                    "get",
                    "post",
                    "put",
                    "patch",
                    "delete",
                    "options",
                    "head",
                }:
                    continue
                responses = operation.setdefault("responses", {})
                for status_code, code in ERROR_CODES.items():
                    response_code = str(status_code)
                    if response_code in responses:
                        responses[response_code]["description"] = (
                            f"Errore API: {code}."
                        )
                        responses[response_code]["content"] = error_reference[
                            "content"
                        ]
                responses.setdefault(
                    "default",
                    {
                        "description": "Errore HTTP con identificativo richiesta.",
                        **error_reference,
                    },
                )

        application.openapi_schema = schema
        return schema

    application.openapi = custom_openapi
    return application


app = create_app()
