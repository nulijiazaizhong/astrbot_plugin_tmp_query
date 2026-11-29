from __future__ import annotations

import asyncio
import re
from typing import Any

from ..config.constants import MAP_SOURCE_ORDER, MAP_SOURCES
from ..config.settings import MapSettings
from ..core.cache import TTLCache
from ..core.exceptions import (
    ConfigurationError,
    HttpStatusError,
    MapMetadataError,
    MapNotFoundError,
    MapSourceNotFoundError,
    ResponseFormatError,
)
from ..core.http import HttpClient
from ..models._parse import parse_models
from ..models.map import City, Country, MapManifest, MapProfile, TileMapInfo


class MapProvider:
    def __init__(self, http: HttpClient, settings: MapSettings):
        self.http = http
        self.settings = settings
        self.cache = TTLCache(settings.cache_max_entries, settings.metadata_ttl_seconds)

    async def _json(self, path: str) -> Any:
        try:
            response = await self.http.request("GET", self.settings.base_url, path)
        except HttpStatusError as exc:
            if exc.status == 404:
                raise MapNotFoundError(f"地图资源不存在: {path}") from exc
            raise
        version = response.headers.get("X-Map-Version")
        expected = path.lstrip("/").split("/", 1)[0]
        if version is not None and version != expected:
            raise MapMetadataError(f"地图响应版本不一致: 期望 {expected}，实际 {version}")
        return response.json()

    async def load_profile(
        self,
        *,
        version: str | None = None,
        game: str | None = None,
        source: str | None = None,
    ) -> MapProfile:
        version = version or self.settings.default_version
        game = game or self.settings.default_game
        game_sources = MAP_SOURCES.get(game)
        if game_sources is None:
            raise ConfigurationError(f"未知地图 game: {game}")
        # 默认 source 属于另一个游戏时（如 ETS2 的 Europe 用于 ATS），回退到该游戏的首个 source。
        source = source or (
            self.settings.default_source if self.settings.default_source in game_sources else MAP_SOURCE_ORDER[game][0]
        )
        if not re.fullmatch(r"\d+\.\d+", version):
            raise ConfigurationError("地图版本必须为 major.minor")
        self.settings.resolve_source(game, source)
        key = (version, game, source)

        async def load() -> MapProfile:
            manifest_path = f"/{version}/{game}/map-manifest.json"
            manifest = MapManifest.from_dict(await self._json(manifest_path))
            if manifest.game != game or manifest.gameVersion != version:
                raise MapMetadataError("manifest 的 game/gameVersion 与请求不一致")
            if source not in manifest.sources:
                raise MapSourceNotFoundError(f"地图 {version}/{game} 未提供 source={source}")
            metadata_path = f"/{version}/{game}/metadata/{source}"
            async with asyncio.TaskGroup() as group:
                info_task = group.create_task(self._json(f"{metadata_path}/TileMapInfo.json"))
                cities_task = group.create_task(self._json(f"{metadata_path}/Cities.json"))
                countries_task = group.create_task(self._json(f"{metadata_path}/Countries.json"))
            try:
                info = TileMapInfo.from_dict(info_task.result())
                cities = tuple(parse_models(City, cities_task.result()))
                countries = tuple(parse_models(Country, countries_task.result()))
            except (ResponseFormatError, TypeError, ValueError) as exc:
                raise MapMetadataError(f"地图元数据格式无效: {metadata_path}") from exc
            return MapProfile(
                base_url=self.settings.base_url,
                version=version,
                game=game,
                source=source,
                info=info,
                cities=cities,
                countries=countries,
            )

        return await self.cache.get_or_load(key, load)

    async def fetch_tile(self, profile: MapProfile, zoom: int, x: int, y: int) -> bytes:
        url = profile.tile_url(zoom, x, y)
        path = url.removeprefix(self.settings.base_url)
        try:
            response = await self.http.request("GET", self.settings.base_url, path, max_bytes=2 * 1024 * 1024)
        except HttpStatusError as exc:
            if exc.status == 404:
                raise MapNotFoundError(f"瓦片不存在: {path}") from exc
            raise
        if response.headers.get("X-Map-Version", profile.version) != profile.version:
            raise MapMetadataError("瓦片版本与 MapProfile 不一致")
        if response.headers.get("Content-Type", "image/png").split(";", 1)[0] != "image/png":
            raise MapMetadataError("瓦片 Content-Type 不是 image/png")
        if not response.body.startswith(b"\x89PNG\r\n\x1a\n") or not response.body.endswith(b"IEND\xaeB`\x82"):
            raise MapMetadataError("瓦片不是有效 PNG 数据")
        return response.body
