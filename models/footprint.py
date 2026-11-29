from dataclasses import dataclass

from .map import MapProfile
from .tmp import Player


@dataclass(frozen=True)
class FootprintPoint:
    x: float
    y: float
    heading: float
    timestamp: int
    server_id: int


@dataclass(frozen=True)
class RouteSegment:
    points: tuple[FootprintPoint, ...]


@dataclass(frozen=True)
class ServerFootprint:
    server_key: str
    label: str
    profile: MapProfile
    points: tuple[FootprintPoint, ...]
    segments: tuple[RouteSegment, ...]
    focus_points: tuple[FootprintPoint, ...]
    distance_km: float
    distance_is_daily_total: bool = False


@dataclass(frozen=True)
class FootprintResult:
    player: Player
    servers: tuple[ServerFootprint, ...]
    errors: tuple[str, ...] = ()
