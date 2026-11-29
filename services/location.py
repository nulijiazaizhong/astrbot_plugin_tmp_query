from __future__ import annotations

import asyncio
import math
from dataclasses import dataclass

from ..clients.tmp_api import TMPAPIClient
from ..core.exceptions import MapCoordinateError, PlayerOfflineError
from ..models.map import MapProfile
from ..models.tmp import MapPlayer, Player
from .map import MapService
from ..utils.coordinate import heading_to_direction


@dataclass(frozen=True)
class LocationResult:
    player: Player
    online: MapPlayer
    server_name: str | None
    location: str | None
    direction: str | None
    profile: MapProfile
    nearby_players: tuple[MapPlayer, ...]


class LocationService:
    def __init__(self, api: TMPAPIClient, maps: MapService):
        self.api = api
        self.maps = maps

    async def locate(self, tmp_id: str) -> LocationResult:
        numeric_id = int(tmp_id)
        player, online_items = await asyncio.gather(
            self.api.player_info(numeric_id),
            self.api.map_player_list(tmp_id=numeric_id),
        )
        online = next((item for item in online_items if item.tmp_id == numeric_id), None)
        if online is None:
            raise PlayerOfflineError("玩家未在线")
        if online.server_id is None or online.axis_x is None or online.axis_y is None:
            raise MapCoordinateError("玩家在线，但暂未获取到有效的位置坐标")
        cx, cy = float(online.axis_x), float(online.axis_y)
        if not math.isfinite(cx) or not math.isfinite(cy):
            raise MapCoordinateError("玩家在线，但暂未获取到有效的位置坐标")

        server, profile, nearby, location = await asyncio.gather(
            self.api.server_info(online.server_id),
            self.maps.profile_for_server(online.server_id),
            self.api.map_player_list(
                server_id=online.server_id,
                a_axis_x=int(cx - 4000),
                a_axis_y=int(cy + 2500),
                b_axis_x=int(cx + 4000),
                b_axis_y=int(cy - 2500),
            ),
            self.maps.place_name(online.server_id, cx, cy),
        )
        nearby_players = tuple(
            item
            for item in nearby
            if item.tmp_id != numeric_id
            and item.axis_x is not None
            and item.axis_y is not None
            and cx - 4000 <= item.axis_x <= cx + 4000
            and cy - 2500 <= item.axis_y <= cy + 2500
            and profile.contains(item.axis_x, item.axis_y)
        )
        direction = heading_to_direction(math.degrees(online.heading)) if online.heading is not None else None
        return LocationResult(player, online, server.server_name, location, direction, profile, nearby_players)
