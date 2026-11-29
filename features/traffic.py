"""TruckersMP traffic conditions."""

import re

from ..core.exceptions import PluginError
from .astrbot_compat import AstrMessageEvent
from .shared import command_text


class TrafficMixin:
    async def _traffic_query(self, event: AstrMessageEvent, server: str):
        try:
            await self.server_service.traffic(server)
        except PluginError as exc:
            yield event.plain_result(str(exc))

    async def tmptraffic(self, event: AstrMessageEvent):
        match = re.search(r"路况\s*(\S+)", command_text(event))
        if not match:
            yield event.plain_result("用法: 服务器 路况 [服务器简称]，例如: 服务器 路况 s1")
            return
        async for result in self._traffic_query(event, match.group(1)):
            yield result
