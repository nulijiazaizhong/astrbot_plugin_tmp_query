from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from ..core.exceptions import MapCoordinateError
from ._parse import parse_model


class MapModel:
    @classmethod
    def from_dict(cls, payload: dict[str, Any]):
        return parse_model(cls, payload)


@dataclass(frozen=True)
class MapManifest(MapModel):
    game: str
    gameVersion: str
    generatedAt: str
    files: int
    bytes: int
    sources: list[str]


@dataclass(frozen=True)
class TileMapInfo(MapModel):
    x1: float
    x2: float
    y1: float
    y2: float
    minZoom: int
    maxZoom: int

    def __post_init__(self) -> None:
        values = (self.x1, self.x2, self.y1, self.y2)
        if not all(math.isfinite(value) for value in values) or self.x1 == self.x2 or self.y1 == self.y2:
            raise MapCoordinateError("TileMapInfo 的坐标范围无效")
        if self.minZoom < 0 or self.maxZoom < self.minZoom or self.maxZoom > 12:
            raise MapCoordinateError("TileMapInfo 的缩放范围无效")


@dataclass(frozen=True)
class City(MapModel):
    Name: str
    Group: str | None = None
    Country: str | None = None
    CountryId: int | None = None
    SourceArchive: str | None = None
    DlcGuard: int | None = None
    X: float | None = None
    Y: float | None = None
    Width: float | None = None
    Height: float | None = None
    CenterX: float | None = None
    CenterY: float | None = None
    NodeX: float | None = None
    NodeY: float | None = None
    MapXOffsets: list[float] = field(default_factory=list)
    MapYOffsets: list[float] = field(default_factory=list)
    LocalizedNames: dict[str, str] = field(default_factory=dict)

    @property
    def name(self) -> str:
        return self.Name

    def display_name(self, locale: str = "zh_cn") -> str:
        return self.LocalizedNames.get(locale) or self.Name


@dataclass(frozen=True)
class Country(MapModel):
    CountryId: int
    Name: str
    CountryCode: str | None = None
    X: float | None = None
    Y: float | None = None
    LocalizedNames: dict[str, str] = field(default_factory=dict)

    def display_name(self, locale: str = "zh_cn") -> str:
        return self.LocalizedNames.get(locale) or self.Name


@dataclass(frozen=True)
class MapProfile:
    base_url: str
    version: str
    game: str
    source: str
    info: TileMapInfo
    cities: tuple[City, ...] = ()
    countries: tuple[Country, ...] = ()

    @staticmethod
    def _finite(x: float, y: float) -> None:
        if not math.isfinite(x) or not math.isfinite(y):
            raise MapCoordinateError("坐标必须是有限数")

    def to_lat_lng(self, x: float, y: float) -> tuple[float, float]:
        self._finite(x, y)
        info = self.info
        return (
            (info.y1 - y) * 512 / (info.y2 - info.y1),
            (x - info.x1) * 512 / (info.x2 - info.x1),
        )

    def to_pixel(self, x: float, y: float, zoom: int) -> tuple[float, float]:
        self._finite(x, y)
        self._validate_zoom(zoom)
        info = self.info
        scale = 512 * (2**zoom)
        return (
            (x - info.x1) * scale / (info.x2 - info.x1),
            (y - info.y1) * scale / (info.y2 - info.y1),
        )

    def tile_coordinates(self, zoom: int, x: float, y: float) -> tuple[int, int]:
        pixel_x, pixel_y = self.to_pixel(x, y, zoom)
        return math.floor(pixel_x / 512), math.floor(pixel_y / 512)

    def tile_url(self, zoom: int, x: int, y: int) -> str:
        self._validate_zoom(zoom)
        if type(x) is not int or type(y) is not int:
            raise ValueError("瓦片索引必须是整数")
        dimension = 2**zoom
        if not (0 <= x < dimension and 0 <= y < dimension):
            raise ValueError("瓦片索引超出当前 zoom 范围")
        return f"{self.base_url}/{self.version}/{self.game}/{self.source}/{zoom}/{x}/{y}.png"

    def contains(self, x: float, y: float) -> bool:
        if not math.isfinite(x) or not math.isfinite(y):
            return False
        info = self.info
        return min(info.x1, info.x2) <= x <= max(info.x1, info.x2) and min(info.y1, info.y2) <= y <= max(
            info.y1, info.y2
        )

    def nearest_city(self, x: float, y: float) -> City | None:
        self._finite(x, y)
        containing = [
            city
            for city in self.cities
            if None not in (city.X, city.Y, city.Width, city.Height)
            and city.X <= x <= city.X + city.Width
            and city.Y <= y <= city.Y + city.Height
        ]
        if containing:
            return min(containing, key=lambda city: city.Width * city.Height)
        candidates = [city for city in self.cities if city.CenterX is not None and city.CenterY is not None]
        return (
            min(candidates, key=lambda city: (city.CenterX - x) ** 2 + (city.CenterY - y) ** 2) if candidates else None
        )

    def _validate_zoom(self, zoom: int) -> None:
        if type(zoom) is not int or not (self.info.minZoom <= zoom <= self.info.maxZoom):
            raise ValueError("zoom 超出当前地图范围")
