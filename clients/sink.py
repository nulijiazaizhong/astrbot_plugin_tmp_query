from __future__ import annotations

from ..core.exceptions import HttpStatusError, ResponseFormatError
from ..core.http import HttpClient


class SinkClient:
    """Sink 短链客户端：按原文 URL 查重后创建短链，slug 由 Sink 自动生成。"""

    def __init__(self, http: HttpClient, base_url: str, token: str):
        self.http = http
        self.base_url = base_url.rstrip("/")
        self.token = token

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}

    def build_short_link(self, slug: str) -> str:
        return f"{self.base_url}/{slug}"

    async def find_by_url(self, url: str) -> str | None:
        """按精确原文 URL 查询已有短链，未命中返回 None。"""
        response = await self.http.request(
            "POST",
            self.base_url,
            "/api/link/search",
            headers=self._headers(),
            json_body={"url": url, "limit": 1},
        )
        payload = response.json()
        if not isinstance(payload, list) or not payload:
            return None
        first = payload[0]
        if not isinstance(first, dict):
            raise ResponseFormatError("Sink 搜索响应必须是对象数组")
        slug = first.get("slug")
        if not isinstance(slug, str) or not slug:
            raise ResponseFormatError("Sink 搜索响应缺少 slug")
        return self.build_short_link(slug)

    async def create(self, url: str) -> str:
        """创建短链；不传 slug，由 Sink 生成纯数字或数字+字母组合。"""
        response = await self.http.request(
            "POST",
            self.base_url,
            "/api/link/create",
            headers=self._headers(),
            json_body={"url": url},
        )
        payload = response.json()
        if not isinstance(payload, dict):
            raise ResponseFormatError("Sink 创建响应必须是对象")
        slug = None
        link = payload.get("link")
        if isinstance(link, dict):
            slug = link.get("slug")
        if not isinstance(slug, str) or not slug:
            raise ResponseFormatError("Sink 创建响应缺少 link.slug")
        return self.build_short_link(slug)

    async def shorten(self, url: str) -> str:
        """返回短链：已有则复用，否则创建。409 冲突时回退为查询结果。"""
        existing = await self.find_by_url(url)
        if existing:
            return existing
        try:
            return await self.create(url)
        except HttpStatusError as exc:
            if exc.status != 409:
                raise
            existing = await self.find_by_url(url)
            if existing:
                return existing
            raise
