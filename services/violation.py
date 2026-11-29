from ..clients.tmp_api import TMPAPIClient
from ..core.exceptions import UnsupportedFeatureError


class ViolationService:
    def __init__(self, api: TMPAPIClient):
        self.api = api

    async def history(self, tmp_id: str):
        await self.api.player_info(int(tmp_id))
        raise UnsupportedFeatureError(
            "完整封禁列表查询",
            "当前 接口 仅提供玩家当前封禁摘要，未提供完整封禁列表；玩家查询仍可显示摘要",
        )
