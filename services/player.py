from __future__ import annotations

import asyncio
from dataclasses import dataclass

from ..clients.tmp_api import TMPAPIClient
from ..core.exceptions import MapCoordinateError, UnsupportedFeatureError
from ..models.tmp import MapPlayer, Player
from .map import MapService


@dataclass(frozen=True)
class PlayerQuery:
    player: Player
    online: MapPlayer | None
    server_name: str | None
    location: str | None


class PlayerService:
    def __init__(self, api: TMPAPIClient, maps: MapService):
        self.api = api
        self.maps = maps

    async def resolve_tmp_id(self, value: str) -> str:
        value = value.strip()
        if len(value) == 17 and value.startswith("7") and value.isdigit():
            raise UnsupportedFeatureError("Steam ID 查询", "当前 接口 未提供按 Steam ID 解析玩家的接口，请使用 TMP ID")
        if not value.isdigit() or int(value) < 1:
            raise ValueError("TMP ID 必须是正整数")
        return str(int(value))

    async def query(self, tmp_id: str) -> PlayerQuery:
        numeric_id = int(tmp_id)
        player, status = await asyncio.gather(
            self.api.player_info(numeric_id),
            self.api.online_player(numeric_id),
        )
        if not status.online or status.server is None:
            return PlayerQuery(player, None, None, None)
        if status.x is None or status.y is None:
            raise MapCoordinateError("玩家在线，但暂未获取到有效的位置坐标")
        online = MapPlayer(
            tmp_id=numeric_id,
            server_id=status.server,
            axis_x=status.x,
            axis_y=status.y,
        )
        location = await self.maps.place_name(status.server, status.x, status.y)
        server_name = status.server_details.get("name")
        if not server_name:
            server = await self.api.server_info(status.server)
            server_name = server.server_name
        return PlayerQuery(player, online, server_name, location)
