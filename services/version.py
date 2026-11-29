from ..clients.tmp_api import TMPAPIClient


class VersionService:
    def __init__(self, api: TMPAPIClient):
        self.api = api

    async def snapshot(self) -> dict:
        version = await self.api.tmp_version()
        return {
            "name": version.tmp_version or "未知",
            "ets2": version.support_game_version or "未知",
            "ats": version.support_ats_game_version or "未知",
            "official": {
                "ets2": version.official_ets2_game_version or "",
                "ats": version.official_ats_game_version or "",
            },
            "numeric": "",
            "stage": "",
            "api_time": "",
        }
