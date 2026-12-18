import logging
from http import HTTPStatus
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException


logger = logging.getLogger(__name__)


class APIErrorResponse(BaseModel):
    code: str = Field(description="Codice stabile dell'errore.")
    message: str = Field(description="Messaggio leggibile per l'utente.")
    detail: Any = Field(description="Dettagli compatibili con il contratto API.")
    request_id: str = Field(description="Identificativo per correlare i log.")


ERROR_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    413: "PAYLOAD_TOO_LARGE",
    415: "UNSUPPORTED_MEDIA_TYPE",
    422: "VALIDATION_ERROR",
    429: "TOO_MANY_REQUESTS",
    500: "INTERNAL_SERVER_ERROR",
    502: "UPSTREAM_ERROR",
    503: "SERVICE_UNAVAILABLE",
    504: "UPSTREAM_TIMEOUT",
}

ERROR_MESSAGES = {
    400: "La richiesta non è valida.",
    401: "Autenticazione richiesta o credenziali non valide.",
    403: "Operazione non autorizzata.",
    404: "Risorsa non trovata.",
    405: "Metodo non consentito per questa risorsa.",
    409: "Conflitto con lo stato corrente della risorsa.",
    413: "Il contenuto supera la dimensione consentita.",
    415: "Formato della richiesta non supportato.",
    422: "I dati della richiesta non sono validi.",
    429: "Troppe richieste. Riprova più tardi.",
    500: "Errore interno del server.",
    502: "Il servizio a monte non è disponibile.",
    503: "Servizio temporaneamente non disponibile.",
    504: "Timeout del servizio a monte.",
}


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "non-disponibile")


def _error_response(
    request: Request,
    *,
    status_code: int,
    code: str,
    message: str,
    detail: object,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    request_id = _request_id(request)
    response_headers = {"X-Request-ID": request_id}
    if headers:
        response_headers.update(headers)
    return JSONResponse(
        status_code=status_code,
        headers=response_headers,
        content=jsonable_encoder(
            {
                "code": code,
                "message": message,
                "detail": detail,
                "request_id": request_id,
            }
        ),
    )


def configure_api_errors(application: FastAPI) -> None:
    @application.middleware("http")
    async def attach_request_id(request: Request, call_next):
        request.state.request_id = str(uuid4())
        response = await call_next(request)
        response.headers.setdefault("X-Request-ID", request.state.request_id)
        return response

    @application.exception_handler(StarletteHTTPException)
    async def handle_http_error(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        code = ERROR_CODES.get(exc.status_code, f"HTTP_{exc.status_code}")
        default_message = ERROR_MESSAGES.get(
            exc.status_code, "La richiesta non è riuscita."
        )
        try:
            default_detail = HTTPStatus(exc.status_code).phrase
        except ValueError:
            default_detail = ""
        message = (
            exc.detail
            if isinstance(exc.detail, str) and exc.detail != default_detail
            else default_message
        )
        return _error_response(
            request,
            status_code=exc.status_code,
            code=code,
            message=message,
            detail=exc.detail,
            headers=exc.headers,
        )

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [
            {
                key: error[key]
                for key in ("type", "loc", "msg")
                if key in error
            }
            for error in exc.errors()
        ]
        return _error_response(
            request,
            status_code=422,
            code="VALIDATION_ERROR",
            message=ERROR_MESSAGES[422],
            detail=details,
        )

    @application.exception_handler(Exception)
    async def handle_unexpected_error(
        request: Request, exc: Exception
    ) -> JSONResponse:
        request_id = _request_id(request)
        logger.exception(
            "Unhandled API exception",
            extra={"request_id": request_id},
        )
        return _error_response(
            request,
            status_code=500,
            code="INTERNAL_SERVER_ERROR",
            message=ERROR_MESSAGES[500],
            detail=ERROR_MESSAGES[500],
        )
