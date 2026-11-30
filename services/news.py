from __future__ import annotations

import asyncio

from ..clients.tmp_api import TMPAPIClient
from ..models.tmp import News


class NewsService:
    SOURCES = ("scs", "truckersmp")

    def __init__(self, api: TMPAPIClient):
        self.api = api

    async def latest(self, source: str) -> News | None:
        items = await self.api.news_list(source, 1)
        return items[0] if items else None

    async def latest_all(self) -> list[News]:
        items = await asyncio.gather(*(self.latest(source) for source in self.SOURCES), return_exceptions=True)
        return [item for item in items if isinstance(item, News)]
