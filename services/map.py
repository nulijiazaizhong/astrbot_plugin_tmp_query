from ..clients.map_provider import MapProvider
from ..core.exceptions import UnsupportedFeatureError
from ..models.map import MapProfile


class MapService:
    PROMODS_SERVER_IDS = frozenset({50, 51})
    ETS2_SERVER_IDS = frozenset({2, 41, 7})
    ATS_SERVER_IDS = frozenset({9, 11, 15, 38})

    def __init__(self, provider: MapProvider):
        self.provider = provider

    async def profile_for_server(self, server_id: int) -> MapProfile:
        if server_id in self.PROMODS_SERVER_IDS:
            return await self.provider.load_profile(game="ETS2", source="TMP_Promods")
        if server_id in self.ATS_SERVER_IDS:
            return await self.provider.load_profile(game="ATS", source="TMP")
        if server_id in self.ETS2_SERVER_IDS:
            return await self.provider.load_profile(game="ETS2", source="TMP")
        raise UnsupportedFeatureError("地图类型解析", f"无法确认服务器 {server_id} 的 game/source，未绘制地图")

    async def place_name(self, server_id: int, x: float, y: float, locale: str = "zh_cn") -> str | None:
        profile = await self.profile_for_server(server_id)
        city = profile.nearest_city(x, y)
        if city is None:
            return None
        countries = {country.CountryId: country for country in profile.countries}
        country = countries.get(city.CountryId)
        city_name = city.display_name(locale)
        country_name = country.display_name(locale) if country else ""
        return f"{country_name}-{city_name}" if country_name else city_name
