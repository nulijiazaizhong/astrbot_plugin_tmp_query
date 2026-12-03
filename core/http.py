from __future__ import annotations

import asyncio
import ipaddress
import json
import re
import socket
from dataclasses import dataclass
from typing import Any, Mapping
from urllib.parse import urlsplit

import aiohttp

from .exceptions import (
    HttpConnectionError,
    HttpStatusError,
    HttpTimeoutError,
    LifecycleError,
    ResponseFormatError,
    ResponseTooLargeError,
)


@dataclass(frozen=True)
class HttpResponse:
    status: int
    headers: Mapping[str, str]
    body: bytes

    def json(self) -> Any:
        try:
            return json.loads(self.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ResponseFormatError("响应不是有效 UTF-8 JSON") from exc


def is_safe_http_url(url: str, *, allow_local_http: bool = False) -> bool:
    raw = str(url).strip()
    try:
        if "\\" in raw or any(char.isspace() or ord(char) < 32 for char in raw):
            return False
        parsed = urlsplit(raw)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return False
        if parsed.username is not None or parsed.password is not None or parsed.fragment or parsed.port == 0:
            return False

        hostname = parsed.hostname.lower().rstrip(".")
        if hostname in {"localhost", "localhost.localdomain"} or hostname.endswith(".localhost"):
            return allow_local_http and parsed.scheme == "http"
        try:
            address = ipaddress.ip_address(hostname)
        except ValueError:
            if (
                not hostname
                or "%" in hostname
                or re.fullmatch(r"(?:0x[0-9a-f]+|[0-9]+)(?:\.(?:0x[0-9a-f]+|[0-9]+))*", hostname)
            ):
                return False
            return parsed.scheme == "https" or allow_local_http
        if address.is_global and not address.is_multicast:
            return parsed.scheme == "https" or allow_local_http
        return allow_local_http and parsed.scheme == "http" and address.is_loopback
    except ValueError:
        return False


async def read_response_bytes(response: Any, limit: int) -> bytes:
    content_length = getattr(response, "content_length", None)
    if content_length is not None and content_length > limit:
        raise ResponseTooLargeError("HTTP 响应超过大小限制")
    content = getattr(response, "content", None)
    if content is not None and hasattr(content, "iter_chunked"):
        chunks = []
        total = 0
        async for chunk in content.iter_chunked(65536):
            total += len(chunk)
            if total > limit:
                raise ResponseTooLargeError("HTTP 响应超过大小限制")
            chunks.append(chunk)
        return b"".join(chunks)
    reader = getattr(response, "read", None)
    if reader is None:
        reader = getattr(response, "json", None)
        if reader is None:
            raise ResponseFormatError("HTTP 响应没有可读正文")
        data = json.dumps(await reader(), ensure_ascii=False).encode("utf-8")
        if len(data) > limit:
            raise ResponseTooLargeError("HTTP 响应超过大小限制")
        return data
    data = await reader()
    if len(data) > limit:
        raise ResponseTooLargeError("HTTP 响应超过大小限制")
    return data


async def read_json(response: Any, limit: int = 8 * 1024 * 1024) -> Any:
    return json.loads((await read_response_bytes(response, limit)).decode("utf-8"))


class HttpClient:
    def __init__(self, settings: Any, logger: Any = None):
        self.settings = settings
        self.logger = logger
        self._session: aiohttp.ClientSession | None = None

    @property
    def session(self) -> aiohttp.ClientSession | None:
        return self._session

    async def start(self) -> aiohttp.ClientSession:
        if self._session is not None and not self._session.closed:
            return self._session
        connector = aiohttp.TCPConnector(
            family=socket.AF_INET,
            limit=self.settings.max_connections,
            limit_per_host=self.settings.max_connections_per_host,
        )
        self._session = aiohttp.ClientSession(
            headers={"User-Agent": "astrBot-TMP-Plugin/v2.0.0"},
            timeout=aiohttp.ClientTimeout(total=self.settings.timeout_seconds),
            connector=connector,
            trust_env=True,
        )
        if self.logger:
            self.logger.info("共享 HTTP 会话已创建")
        return self._session

    async def close(self) -> None:
        session, self._session = self._session, None
        if session is not None:
            await session.close()
            if self.logger:
                self.logger.info("共享 HTTP 会话已关闭")

    async def __aenter__(self) -> HttpClient:
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()

    async def request(
        self,
        method: str,
        base_url: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
        max_bytes: int | None = None,
        json_body: Any = None,
    ) -> HttpResponse:
        session = self._session
        if session is None or session.closed:
            raise LifecycleError("HTTP 会话尚未启动或已经关闭")
        if not path.startswith("/") or path.startswith("//"):
            raise ValueError("请求路径必须是站内相对路径")
        limit = max_bytes or self.settings.max_response_bytes
        attempts = self.settings.max_retries + 1
        for attempt in range(attempts):
            try:
                async with session.request(
                    method,
                    base_url.rstrip("/") + path,
                    params=params,
                    headers=headers,
                    json=json_body,
                    allow_redirects=False,
                ) as response:
                    body = await read_response_bytes(response, limit)
                    if response.status >= 400:
                        retry_after = response.headers.get("Retry-After")
                        try:
                            retry_seconds = float(retry_after) if retry_after is not None else None
                        except ValueError:
                            retry_seconds = None
                        raise HttpStatusError(response.status, path, retry_seconds, body)
                    return HttpResponse(
                        status=response.status,
                        headers=dict(response.headers),
                        body=body,
                    )
            except HttpStatusError as exc:
                if not exc.retryable or attempt + 1 >= attempts:
                    raise
                delay = self._retry_delay(exc, attempt)
            except asyncio.TimeoutError as exc:
                if attempt + 1 >= attempts:
                    raise HttpTimeoutError(f"请求超时: {method} {path}") from exc
                delay = self._retry_delay(None, attempt)
            except aiohttp.ClientError as exc:
                if attempt + 1 >= attempts:
                    raise HttpConnectionError(f"请求失败: {method} {path}: {exc}") from exc
                delay = self._retry_delay(None, attempt)
            if self.logger:
                self.logger.warning(f"请求将在 {delay:.2f}s 后重试: {method} {path} ({attempt + 1}/{attempts})")
            await asyncio.sleep(delay)
        raise AssertionError("unreachable")

    def _retry_delay(self, error: HttpStatusError | None, attempt: int) -> float:
        if error is not None and error.retry_after is not None:
            return min(30.0, max(0.0, error.retry_after))
        return min(30.0, self.settings.retry_backoff_seconds * (2**attempt))
