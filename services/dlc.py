from ..clients.tmp_api import TMPAPIClient
from ..models.tmp import Dlc


class DlcService:
    def __init__(self, api: TMPAPIClient):
        self.api = api

    async def all_dlcs(self) -> list[Dlc]:
        return await self.api.dlc_list()

    async def map_dlcs(self) -> list[Dlc]:
        return await self.api.dlc_list(1)

    async def dlcs(self, dlc_type: int) -> list[Dlc]:
        return await self.api.dlc_list(dlc_type)
