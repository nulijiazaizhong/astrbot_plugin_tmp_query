from typing import ClassVar

from ..clients.tmp_api import TMPAPIClient
from ..core.exceptions import PluginError
from ..models.tmp import Server, TrafficLocation


class ServerService:
    # shortcut: 接口 没有 game 字段，这里按当前已知 serverId 分类；新增服务器需同步此表。
    GAME_SERVER_IDS: ClassVar[dict[str, frozenset[int]]] = {
        "ETS2": frozenset({2, 7, 15, 30, 41, 50, 51}),
        "ATS": frozenset({8, 10, 45}),
    }

    TRAFFIC_SERVERS: ClassVar[dict[str, str]] = {
        "s1": "sim1",
        "s2": "sim2",
        "p": "eupromods1",
        "a": "arc1",
    }

    def __init__(self, api: TMPAPIClient):
        self.api = api

    async def list_for_game(self, game: str) -> list[Server]:
        game = str(game or "").strip().upper()
        server_ids = self.GAME_SERVER_IDS.get(game)
        if server_ids is None:
            raise ValueError("game 必须是 ETS2 或 ATS")
        servers = await self.api.server_list()
        return [server for server in servers if server.server_id in server_ids]

    async def traffic(self, server: str) -> list[TrafficLocation]:
        server_key = self.TRAFFIC_SERVERS.get(str(server or "").strip().lower())
        if server_key is None:
            raise PluginError("服务器参数无效，请使用 s1、s2、a、p")
        areas = await self.api.traffic("ets2", server_key)
        locations = [location for area in areas for location in area.locations if location.players > 0]
        return sorted(locations, key=lambda location: location.players, reverse=True)[:10]
