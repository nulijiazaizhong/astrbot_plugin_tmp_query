import asyncio

from ..clients.tmp_api import TMPAPIClient
from ..models.tmp import Player, PlayerBan


class ViolationService:
    def __init__(self, api: TMPAPIClient):
        self.api = api

    async def history(self, tmp_id: str) -> tuple[Player, list[PlayerBan]]:
        numeric_id = int(tmp_id)
        return await asyncio.gather(self.api.player_info(numeric_id), self.api.player_bans(numeric_id))
