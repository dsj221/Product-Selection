import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Protocol

import httpx2

from app.config import Settings

MAX_RESPONSE_BYTES = 256 * 1024


class ModelCallError(RuntimeError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


class JsonCompletionProvider(Protocol):
    async def complete_json(self, system_prompt: str, user_payload: str) -> str: ...


class OpenAICompatibleAdapter:
    def __init__(self, client: httpx2.AsyncClient, endpoint: str, settings: Settings) -> None:
        self._client = client
        self._endpoint = endpoint
        self._model = settings.llm_model.strip()
        self._max_output_tokens = settings.llm_max_output_tokens
        self._timeout = settings.llm_timeout_seconds
        self._slots = asyncio.Semaphore(settings.llm_max_concurrency)

    async def complete_json(self, system_prompt: str, user_payload: str) -> str:
        body = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_payload},
            ],
            "response_format": {"type": "json_object"},
            "stream": False,
            "max_tokens": self._max_output_tokens,
        }
        data = bytearray()
        try:
            # Bound both queueing and HTTP I/O with the same elapsed-time budget.
            async with asyncio.timeout(self._timeout), self._slots:
                async with self._client.stream("POST", self._endpoint, json=body) as response:
                    _check_status(response.status_code)
                    async for chunk in response.aiter_bytes(chunk_size=16 * 1024):
                        data.extend(chunk)
                        if len(data) > MAX_RESPONSE_BYTES:
                            raise ModelCallError("LLM_RESPONSE_TOO_LARGE")
        except (TimeoutError, httpx2.TimeoutException):
            raise ModelCallError("LLM_TIMEOUT") from None
        except httpx2.RequestError:
            raise ModelCallError("LLM_UNAVAILABLE") from None
        return _completion_content(data)


def _check_status(status: int) -> None:
    if status == 408:
        raise ModelCallError("LLM_TIMEOUT")
    if status == 429:
        raise ModelCallError("LLM_RATE_LIMITED")
    if status >= 500:
        raise ModelCallError("LLM_UNAVAILABLE")
    if not 200 <= status < 300:
        raise ModelCallError("LLM_REQUEST_REJECTED")


def _completion_content(data: bytearray) -> str:
    try:
        choices = json.loads(data)["choices"]
        if not isinstance(choices, list) or len(choices) != 1:
            raise ValueError
        choice = choices[0]
        message = choice["message"]
        reason = choice["finish_reason"]
        if not isinstance(message, dict):
            raise ValueError
    except (ValueError, TypeError, KeyError, RecursionError):
        raise ModelCallError("LLM_INVALID_RESPONSE") from None
    if message.get("refusal") or reason == "content_filter":
        raise ModelCallError("LLM_REFUSED")
    if reason == "length":
        raise ModelCallError("LLM_OUTPUT_TRUNCATED")
    if reason == "insufficient_system_resource":
        raise ModelCallError("LLM_UNAVAILABLE")
    content = message.get("content")
    if reason != "stop" or not isinstance(content, str) or not content.strip():
        raise ModelCallError("LLM_INVALID_RESPONSE")
    return content


@asynccontextmanager
async def configured_llm(
    settings: Settings, *, transport: httpx2.AsyncBaseTransport | None = None
) -> AsyncIterator[OpenAICompatibleAdapter]:
    url = settings.llm_base_url
    if (
        settings.llm_provider != "openai_compatible"
        or url is None
        or not settings.llm_model.strip()
    ):
        raise ModelCallError("LLM_NOT_CONFIGURED")
    loopback = url.host in {"localhost", "127.0.0.1", "[::1]"}
    if any((url.username, url.password, url.query, url.fragment)) or (
        url.scheme != "https" and not loopback
    ):
        raise ModelCallError("LLM_INVALID_ENDPOINT")
    key = settings.llm_api_key.get_secret_value().strip()
    if not key and not loopback:
        raise ModelCallError("LLM_NOT_CONFIGURED")
    headers = {"Accept": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    endpoint = f"{str(url).rstrip('/')}/chat/completions"
    async with httpx2.AsyncClient(
        headers=headers,
        timeout=settings.llm_timeout_seconds,
        follow_redirects=False,
        trust_env=False,
        transport=transport,
    ) as client:
        yield OpenAICompatibleAdapter(client, endpoint, settings)
