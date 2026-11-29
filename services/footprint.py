from __future__ import annotations

import asyncio
import math
from collections.abc import Callable
from datetime import datetime

from ..clients.tmp_api import TMPAPIClient
from ..models.footprint import FootprintPoint, FootprintResult, RouteSegment, ServerFootprint
from ..models.map import MapProfile
from ..models.tmp import MapPlayerHistory
from ..utils.time import BEIJING_TZ, parse_tmp_time
from .map import MapService


class FootprintService:
    SERVERS = {
        "sim1": ("SIM1", (2,)),
        "sim2": ("SIM2", (41,)),
        "arc1": ("Arc", (7,)),
        "eupromods1": ("ProMods", (50, 51)),
    }
    ORDER = ("sim1", "sim2", "arc1", "eupromods1")
    ALIASES = {
        "s1": "sim1",
        "simulation1": "sim1",
        "s2": "sim2",
        "simulation2": "sim2",
        "a": "arc1",
        "arc": "arc1",
        "arcade": "arc1",
        "p": "eupromods1",
        "promods": "eupromods1",
        "promods1": "eupromods1",
    }

    def __init__(self, api: TMPAPIClient, maps: MapService, now: Callable[[], datetime] | None = None):
        self.api = api
        self.maps = maps
        self.now = now or (lambda: datetime.now(BEIJING_TZ))

    async def query(self, tmp_id: str, server_key: str | None = None) -> FootprintResult:
        server_key = self.ALIASES.get(server_key, server_key)
        if server_key is not None and server_key not in self.SERVERS:
            raise ValueError("服务器参数无效，请使用 s1、s2、a、p")
        player = await self.api.player_info(int(tmp_id))
        now = self.now().astimezone(BEIJING_TZ)
        start = now.replace(hour=0, minute=0, second=0, microsecond=0).strftime("%Y-%m-%d %H:%M:%S")
        end = now.replace(hour=23, minute=59, second=59, microsecond=0).strftime("%Y-%m-%d %H:%M:%S")
        keys = (server_key,) if server_key else self.ORDER
        results = await asyncio.gather(
            *(self._query_server(player, key, start, end) for key in keys),
            return_exceptions=True,
        )
        servers = []
        errors = []
        for key, result in zip(keys, results):
            if isinstance(result, Exception):
                if server_key:
                    raise result
                errors.append(f"{key}: {result}")
            elif result is not None:
                servers.append(result)
        return FootprintResult(player, tuple(servers), tuple(errors))

    async def _query_server(self, player, key: str, start: str, end: str) -> ServerFootprint | None:
        label, server_ids = self.SERVERS[key]
        histories = await asyncio.gather(
            *(self.api.player_history(player.tmp_id, server_id, start, end) for server_id in server_ids)
        )
        profile = await self.maps.profile_for_server(server_ids[0])
        normalized = []
        for server_id, items in zip(server_ids, histories):
            for index, item in enumerate(items):
                point = self._normalize(item, server_id, profile, index)
                if point is not None:
                    normalized.append(point)
        normalized.sort(key=lambda item: item.timestamp or 0)
        if not normalized:
            return None
        segments = self._segments(normalized)
        focus = max(segments, key=lambda segment: len(segment.points)).points
        distance = self._distance(segments)
        daily_total = False
        if distance == 0:
            if (player.today_mileage or 0) > 0:
                distance = player.today_mileage / 1000
                daily_total = True
        return ServerFootprint(key, label, profile, tuple(normalized), tuple(segments), focus, distance, daily_total)

    @staticmethod
    def _normalize(item: MapPlayerHistory, server_id: int, profile: MapProfile, index: int) -> FootprintPoint | None:
        if item.server_id != server_id or item.axis_x is None or item.axis_y is None:
            return None
        x, y = float(item.axis_x), float(item.axis_y)
        if not math.isfinite(x) or not math.isfinite(y) or not profile.contains(x, y):
            return None
        return FootprintPoint(x, y, item.heading or 0.0, parse_tmp_time(item.update_time) or index, server_id)

    @staticmethod
    def _segments(points: list[FootprintPoint]) -> list[RouteSegment]:
        segments: list[RouteSegment] = []
        current = [points[0]]
        for previous, point in zip(points, points[1:]):
            jump = math.hypot(point.x - previous.x, point.y - previous.y) * 19 > 30000
            timeout = bool(previous.timestamp and point.timestamp and point.timestamp - previous.timestamp > 90)
            if jump or timeout:
                segments.append(RouteSegment(tuple(current)))
                current = []
            current.append(point)
        segments.append(RouteSegment(tuple(current)))
        return segments

    @staticmethod
    def _distance(segments: list[RouteSegment]) -> float:
        meters = 0.0
        for segment in segments:
            for first, second in zip(segment.points, segment.points[1:]):
                meters += math.hypot(second.x - first.x, second.y - first.y) * 19
        return round(meters / 1000, 3)
