from ..clients.tmp_api import TMPAPIClient
from ..core.exceptions import UnsupportedFeatureError
from ..models.tmp import Server


class ServerService:
    # shortcut: 接口 没有 game 字段，这里按当前已知 serverId 分类；新增服务器需同步此表。
    GAME_SERVER_IDS = {
        "ETS2": frozenset({2, 7, 15, 30, 41, 50, 51}),
        "ATS": frozenset({8, 10, 45}),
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

    async def traffic(self, server: str):
        raise UnsupportedFeatureError("路况查询", "当前 接口 未提供热门路况接口")
