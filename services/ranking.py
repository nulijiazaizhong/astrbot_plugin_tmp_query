from dataclasses import dataclass

from ..clients.tmp_api import TMPAPIClient
from ..core.exceptions import PluginError
from ..models.tmp import MileageRanking, Player


@dataclass(frozen=True)
class RankingResult:
    items: tuple[MileageRanking, ...]
    personal: MileageRanking | None
    player: Player | None


class RankingService:
    def __init__(self, api: TMPAPIClient):
        self.api = api

    async def leaderboard(self, ranking_type: int, bound_tmp_id: str | None = None) -> RankingResult:
        items = await self.api.mileage_ranking(ranking_type, ranking_count=10)
        if not bound_tmp_id:
            return RankingResult(tuple(items), None, None)
        try:
            personal_items = await self.api.mileage_ranking(ranking_type, tmp_id=int(bound_tmp_id))
            player = await self.api.player_info(int(bound_tmp_id))
        except PluginError:
            return RankingResult(tuple(items), None, None)
        personal = personal_items[0] if personal_items else None
        return RankingResult(tuple(items), personal, player)
