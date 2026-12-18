from collections.abc import AsyncIterator
from urllib.parse import quote

import httpx
from fastapi import HTTPException, status
from pydantic import SecretStr


class MistralAPIClient:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: SecretStr,
        timeout_seconds: float,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds

    async def request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, object] | None = None,
        data: dict[str, str] | None = None,
        files: dict[str, tuple[str, bytes, str]] | None = None,
    ) -> dict[str, object]:
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.request(
                    method,
                    f"{self.base_url}/{path.lstrip('/')}",
                    headers={
                        "Authorization": (
                            f"Bearer {self.api_key.get_secret_value()}"
                        )
                    },
                    json=json,
                    data=data,
                    files=files,
                )
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Il provider Mistral non ha risposto entro il tempo previsto.",
            ) from exc
        except httpx.HTTPStatusError as exc:
            upstream_status = exc.response.status_code
            raise HTTPException(
                status_code=(
                    upstream_status
                    if upstream_status < 500
                    else status.HTTP_502_BAD_GATEWAY
                ),
                detail=f"Il provider Mistral ha restituito HTTP {upstream_status}.",
            ) from exc
        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Impossibile raggiungere il provider Mistral.",
            ) from exc

        try:
            payload = response.json()
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Il provider Mistral ha restituito una risposta non valida.",
            ) from exc
        if not isinstance(payload, dict):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Il provider Mistral ha restituito una risposta non valida.",
            )
        return payload

    async def stream(
        self,
        path: str,
        payload: dict[str, object],
    ) -> tuple[AsyncIterator[bytes], str]:
        client = httpx.AsyncClient(timeout=self.timeout_seconds)
        try:
            request = client.build_request(
                "POST",
                f"{self.base_url}/{path.lstrip('/')}",
                headers={
                    "Authorization": (
                        f"Bearer {self.api_key.get_secret_value()}"
                    )
                },
                json=payload,
            )
            response = await client.send(request, stream=True)
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            await client.aclose()
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Il provider Mistral non ha risposto entro il tempo previsto.",
            ) from exc
        except httpx.HTTPStatusError as exc:
            upstream_status = exc.response.status_code
            await exc.response.aclose()
            await client.aclose()
            raise HTTPException(
                status_code=(
                    upstream_status
                    if upstream_status < 500
                    else status.HTTP_502_BAD_GATEWAY
                ),
                detail=f"Il provider Mistral ha restituito HTTP {upstream_status}.",
            ) from exc
        except httpx.RequestError as exc:
            await client.aclose()
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Impossibile raggiungere il provider Mistral.",
            ) from exc

        async def content() -> AsyncIterator[bytes]:
            try:
                async for chunk in response.aiter_raw():
                    yield chunk
            finally:
                await response.aclose()
                await client.aclose()

        media_type = response.headers.get("content-type", "text/event-stream")
        return content(), media_type


def quote_path_segment(value: str) -> str:
    return quote(value, safe="")
