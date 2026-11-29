from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Mapping

from ..core.exceptions import ConfigurationError
from ..core.http import is_safe_http_url
from .constants import (
    DEFAULT_MAP_BASE_URL,
    DEFAULT_MAP_GAME,
    DEFAULT_MAP_SOURCE,
    DEFAULT_MAP_VERSION,
    DEFAULT_TMP_API_BASE_URL,
    HTTP_TIMEOUT_SECONDS,
    MAP_GAMES,
    MAP_SOURCE_ORDER,
    MAP_SOURCES,
)


def _base_url(value: str) -> str:
    url = str(value or "").strip().rstrip("/")
    if not is_safe_http_url(url, allow_local_http=True):
        raise ConfigurationError("服务地址必须是有效的 HTTP(S) URL，且不能包含凭证或 fragment")
    return url


def _positive_int(value: Any, name: str, minimum: int = 0) -> int:
    if isinstance(value, bool):
        raise ConfigurationError(f"{name} 必须是整数")
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ConfigurationError(f"{name} 必须是整数") from exc
    if parsed < minimum:
        raise ConfigurationError(f"{name} 不能小于 {minimum}")
    return parsed


def _positive_float(value: Any, name: str) -> float:
    if isinstance(value, bool):
        raise ConfigurationError(f"{name} 必须是数字")
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ConfigurationError(f"{name} 必须是数字") from exc
    if parsed <= 0:
        raise ConfigurationError(f"{name} 必须大于 0")
    return parsed


def _megabytes_to_bytes(value: Any) -> int:
    return _positive_int(value, "http_max_response_mb", 1) * 1024 * 1024


def _config_items(value: Any, name: str) -> tuple[str, ...]:
    if isinstance(value, str):
        values = (value,)
    elif isinstance(value, (list, tuple, set)):
        values = value
    else:
        raise ConfigurationError(f"{name} 必须是多选列表或逗号分隔的字符串")
    items = []
    for value_item in values:
        items.extend(part for part in re.split(r"[,\s]+", str(value_item).strip()) if part)
    return tuple(items)


@dataclass(frozen=True)
class HttpSettings:
    timeout_seconds: float = HTTP_TIMEOUT_SECONDS
    max_retries: int = 2
    retry_backoff_seconds: float = 0.25
    max_response_bytes: int = 8 * 1024 * 1024
    max_connections: int = 100
    max_connections_per_host: int = 20

    def __post_init__(self) -> None:
        # 配置 schema 中 http_retry_backoff_seconds 为字符串，校验后必须写回解析值，
        # 否则重试退避会变成 str * int，触发 min(30.0, str) 的 TypeError。
        object.__setattr__(self, "timeout_seconds", _positive_float(self.timeout_seconds, "http_timeout_seconds"))
        object.__setattr__(self, "max_retries", _positive_int(self.max_retries, "http_max_retries"))
        object.__setattr__(
            self, "retry_backoff_seconds", _positive_float(self.retry_backoff_seconds, "http_retry_backoff_seconds")
        )
        object.__setattr__(
            self, "max_response_bytes", _positive_int(self.max_response_bytes, "http_max_response_bytes", 1)
        )
        object.__setattr__(self, "max_connections", _positive_int(self.max_connections, "http_max_connections", 1))
        object.__setattr__(
            self,
            "max_connections_per_host",
            _positive_int(self.max_connections_per_host, "http_max_connections_per_host", 1),
        )


@dataclass(frozen=True)
class TMPAPISettings:
    base_url: str = DEFAULT_TMP_API_BASE_URL
    auth_header: str | None = None
    auth_value: str | None = None
    concurrency: int = 6

    def __post_init__(self) -> None:
        object.__setattr__(self, "base_url", _base_url(self.base_url))
        _positive_int(self.concurrency, "tmp_api_concurrency", 1)
        if bool(self.auth_header) != bool(self.auth_value):
            raise ConfigurationError("接口 认证 header 和 value 必须同时配置")
        if self.auth_header and not re.fullmatch(r"[A-Za-z0-9-]+", self.auth_header):
            raise ConfigurationError("接口 认证 header 无效")
        if self.auth_value and any(char in self.auth_value for char in "\r\n"):
            raise ConfigurationError("接口 认证 value 不能包含换行")

    def auth_headers(self) -> dict[str, str]:
        return {self.auth_header: self.auth_value} if self.auth_header and self.auth_value else {}


@dataclass(frozen=True)
class MapSettings:
    base_url: str = DEFAULT_MAP_BASE_URL
    default_version: str = DEFAULT_MAP_VERSION
    default_game: str = DEFAULT_MAP_GAME
    default_source: str = DEFAULT_MAP_SOURCE
    games: tuple[str, ...] = MAP_GAMES
    sources: tuple[str, ...] = MAP_SOURCE_ORDER["ETS2"]
    metadata_ttl_seconds: int = 300
    cache_max_entries: int = 64

    def __post_init__(self) -> None:
        object.__setattr__(self, "base_url", _base_url(self.base_url))
        if not re.fullmatch(r"\d+\.\d+", self.default_version):
            raise ConfigurationError("地图版本必须为 major.minor，例如 1.62")
        if not self.games:
            raise ConfigurationError("map_games 不能为空")
        for game in self.games:
            if game not in MAP_SOURCES:
                raise ConfigurationError(f"未知游戏: {game}")
        if self.default_game not in self.games:
            raise ConfigurationError("map_default_game 必须包含在 map_games 中")
        self.resolve_source(self.default_game, self.default_source)
        if not self.sources:
            raise ConfigurationError("map.sources 不能为空")
        for source in self.sources:
            if not any(source in MAP_SOURCES[game] for game in self.games):
                raise ConfigurationError(f"未知地图 source: {source}")
        if self.default_source not in self.sources:
            raise ConfigurationError("map_default_source 必须包含在 map_sources 中")
        _positive_int(self.metadata_ttl_seconds, "map_metadata_ttl_seconds", 1)
        _positive_int(self.cache_max_entries, "map_cache_max_entries", 1)

    @staticmethod
    def parse_games(value: Any) -> tuple[str, ...]:
        games = MAP_GAMES if value is None else _config_items(value, "map.games")
        if not games:
            games = MAP_GAMES
        for game in games:
            if game not in MAP_SOURCES:
                raise ConfigurationError(f"未知游戏: {game}")
        return games

    @staticmethod
    def parse_sources(value: Any, game: str) -> tuple[str, ...]:
        sources = MAP_SOURCE_ORDER[game] if value is None else _config_items(value, "map.sources")
        return sources or MAP_SOURCE_ORDER[game]

    @staticmethod
    def resolve_source(game: str, source: str) -> tuple[str, str]:
        if game not in MAP_SOURCES or source not in MAP_SOURCES[game]:
            raise ConfigurationError(f"未知地图 game/source: {game}/{source}")
        return game, source


@dataclass(frozen=True)
class PluginSettings:
    http: HttpSettings
    tmp_api: TMPAPISettings
    map: MapSettings
    log_level: str = "INFO"

    def __post_init__(self) -> None:
        if self.log_level not in {"DEBUG", "INFO", "WARNING", "ERROR"}:
            raise ConfigurationError("log_level 必须为 DEBUG/INFO/WARNING/ERROR")

    @staticmethod
    def _section(raw: Mapping[str, Any], name: str) -> Mapping[str, Any]:
        value = raw.get(name)
        return value if isinstance(value, Mapping) else {}

    @classmethod
    def from_mapping(cls, config: Mapping[str, Any] | None) -> PluginSettings:
        raw = config or {}
        # http_timeout_seconds / http_max_connections / http_max_connections_per_host、
        # map_default_game / map_default_source / map_metadata_ttl_seconds / map_cache_max_entries
        # 不暴露到 WebUI，固定使用下方硬编码默认值。
        http_raw = cls._section(raw, "http")
        tmp_api_raw = cls._section(raw, "tmp_api")
        map_raw = cls._section(raw, "map")
        display_raw = cls._section(raw, "display")
        http = HttpSettings(
            max_retries=http_raw.get("max_retries", 2),
            retry_backoff_seconds=http_raw.get("retry_backoff_seconds", 0.25),
            max_response_bytes=_megabytes_to_bytes(http_raw.get("max_response_mb", 8)),
        )

        tmp_api = TMPAPISettings(
            base_url=tmp_api_raw.get("base_url") or DEFAULT_TMP_API_BASE_URL,
            auth_header=str(tmp_api_raw.get("auth_header") or "") or None,
            auth_value=str(tmp_api_raw.get("auth_value") or "") or None,
            concurrency=tmp_api_raw.get("concurrency", 6),
        )

        games = MapSettings.parse_games(map_raw.get("games"))
        game = DEFAULT_MAP_GAME if DEFAULT_MAP_GAME in games else games[0]
        sources = MapSettings.parse_sources(map_raw.get("sources"), game)
        if DEFAULT_MAP_SOURCE in sources:
            default_source = DEFAULT_MAP_SOURCE
        else:
            default_source = next(
                (source for source in sources if source in MAP_SOURCES[game]),
                None,
            )
        if default_source is None:
            raise ConfigurationError(f"map.sources 未包含默认游戏 {game} 可用的 source")
        map_settings = MapSettings(
            base_url=map_raw.get("base_url") or DEFAULT_MAP_BASE_URL,
            default_version=map_raw.get("default_version", DEFAULT_MAP_VERSION),
            default_game=game,
            default_source=default_source,
            games=games,
            sources=sources,
        )
        log_level = str(display_raw.get("log_level", "INFO")).upper()
        return cls(http=http, tmp_api=tmp_api, map=map_settings, log_level=log_level)
