from ..clients.tmp_api import TMPAPIClient
from ..models.event import Event
from ..models.tmp import ServerTime


class EventService:
    def __init__(self, api: TMPAPIClient):
        self.api = api

    async def game_time(self) -> ServerTime:
        return await self.api.server_time()

    async def event_detail(self, event_id: str) -> Event:
        if not event_id.isdigit() or int(event_id) < 1:
            raise ValueError("活动 ID 必须是正整数")
        return await self.api.event_detail(int(event_id))
