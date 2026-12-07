"""TruckersMP traffic conditions."""

import re
from typing import ClassVar

from ..core.exceptions import PluginError
from .astrbot_compat import AstrMessageEvent, Image, MessageEventResult
from .shared import command_text


class TrafficMixin:
    _GAME_LABELS: ClassVar[dict[str, str]] = {"e": "ETS2（欧卡）", "a": "ATS（美卡）"}
    _USAGE = (
        "用法: 路况 [游戏] [服务器] 或 服务器 路况 [游戏] [服务器]\n"
        "游戏: e = ETS2（欧洲卡车模拟2），a = ATS（美国卡车模拟）\n"
        "ETS2 服务器: s1、s2、p、a；ATS 服务器: s1、s2、a\n"
        "例如: 路况 e s1（欧卡 Simulation 1）、路况 a s1（美卡 EU Simulation）"
    )

    async def _traffic_query(self, event: AstrMessageEvent, game: str, server: str, force_text: bool = False):
        try:
            items = await self.server_service.traffic(game, server)
        except PluginError as exc:
            yield MessageEventResult().message(str(exc)).use_t2i(False)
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
        game_label = self._GAME_LABELS.get(game.strip().lower(), game.strip().upper())
        lines = [
            f"{game_label} 服务器热门路况（{server.strip().upper()}）",
            "",
            "| # | 地点 | 路况 | 人数 |",
            "| ---: | --- | --- | ---: |",
        ]
        for index, item in enumerate(items, 1):
            country, _ = await self._translate_country_city(item.country, None)
            match = re.fullmatch(r"(.*?)\s*\(([^()]*)\)\s*", item.name.strip())
            raw_name = match.group(1).strip() if match else item.name.strip()
            place_type = match.group(2).strip() if match else ""
            name = await self._translate_traffic_name(raw_name)
            location = f"{country or '未知区域'} {name}"
            if place_type:
                location += f"（{type_map.get(place_type, place_type)}）"
            location = location.replace("|", "\\|").replace("\n", " ")
            severity = severity_map.get(item.new_severity or "", item.new_severity or "未知")
            lines.append(f"| {index} | {location} | {severity} | {item.players} |")

        message = "\n".join(lines)
        get_interaction = getattr(event, "get_button_interaction", None)
        is_button_interaction = callable(get_interaction) and get_interaction() is not None
        if not force_text and not is_button_interaction:
            image = await self._render_text_to_image(message)
            if isinstance(image, (bytes, bytearray)):
                yield event.chain_result([Image.fromBytes(image)])
                return
            if isinstance(image, str) and image.startswith("http"):
                yield event.chain_result([Image.fromURL(image)])
                return

        get_platform = getattr(event, "get_platform_name", None)
        platform = get_platform() if callable(get_platform) else ""
        if force_text or is_button_interaction or platform in {"aiocqhttp", "qq_official", "qq_official_webhook"}:
            yield MessageEventResult().message(message).use_t2i(False)
        else:
            yield event.plain_result(message)

    async def tmptraffic(self, event: AstrMessageEvent):
        match = re.fullmatch(
            r"(?:服务器\s+)?路况(?:\s+(\S+))?(?:\s+(\S+))?",
            command_text(event),
            flags=re.IGNORECASE,
        )
        if not match or not all(match.groups()):
            yield MessageEventResult().message(self._USAGE).use_t2i(False)
            return
        async for result in self._traffic_query(event, match.group(1), match.group(2)):
            yield result
