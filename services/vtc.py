from ..clients.tmp_api import TMPAPIClient
from ..models.tmp import Vtc


class VtcService:
    def __init__(self, api: TMPAPIClient):
        self.api = api

    async def detail(self, vtc_id: str) -> Vtc:
        return await self.api.vtc_info(int(vtc_id))
