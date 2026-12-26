from ..clients.tmp_api import TMPAPIClient
from ..models.tmp import VtcMember
from ..models.vtc import VtcCollection, VtcDetails


class VtcService:
    def __init__(self, api: TMPAPIClient):
        self.api = api

    async def index(self) -> VtcCollection:
        return await self.api.vtc_list()

    async def detail(self, vtc_id: str, **query) -> VtcDetails:
        return await self.api.vtc_info(int(vtc_id), **query)

    async def members(self, vtc_id: str) -> list[VtcMember]:
        return await self.api.vtc_members(int(vtc_id))
