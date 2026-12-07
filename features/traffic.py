"""TruckersMP traffic conditions."""

import re

from ..core.exceptions import PluginError
from .astrbot_compat import AstrMessageEvent
from .shared import command_text


class TrafficMixin:
    async def _traffic_query(self, event: AstrMessageEvent, server: str):
        try:
            items = await self.server_service.traffic(server)
        except PluginError as exc:
            yield event.plain_result(str(exc))
            return
        if not items:
            yield event.plain_result("当前服务器暂无热门路况数据。")
            return

        severity_map = {
            "Fluid": "畅通",
            "Moderate": "正常",
            "Congested": "缓慢",
            "Heavy": "拥堵",
        }
        type_map = {
            "City": "城市",
            "Road": "公路",
            "Intersection": "十字路口",
        }
        lines = []
        for index, item in enumerate(items, 1):
            country, _ = await self._translate_country_city(item.country, None)
            match = re.fullmatch(r"(.*?)\s*\(([^()]*)\)\s*", item.name.strip())
            raw_name = match.group(1).strip() if match else item.name.strip()
            place_type = match.group(2).strip() if match else ""
            name = await self._translate_traffic_name(raw_name)
            location = f"{country or '未知区域'} {name}"
            if place_type:
                location += f"（{type_map.get(place_type, place_type)}）"
            severity = severity_map.get(item.new_severity or "", item.new_severity or "未知")
            lines.append(f"{index}. {location}\n路况: {severity} | 人数: {item.players}")

        message = f"服务器热门路况（{server.strip().upper()}）\n" + "=" * 20 + "\n" + "\n\n".join(lines)
        yield event.plain_result(message)

    async def tmptraffic(self, event: AstrMessageEvent):
        match = re.search(r"路况\s*(\S+)", command_text(event))
        if not match:
            yield event.plain_result("用法: 路况 [服务器简称] 或 服务器 路况 [服务器简称]，例如: 路况 s1、s2、p、a")
            return
        async for result in self._traffic_query(event, match.group(1)):
            yield result
