from ..models.footprint import FootprintPoint, FootprintResult
from .map import legacy_map_type, map_profile_payload

COLORS = {"SIM1": "#50afe8", "SIM2": "#72ddb0", "Arc": "#ffb45c", "ProMods": "#c58aff"}


def point_payload(point: FootprintPoint) -> dict:
    return {"axisX": point.x, "axisY": point.y, "heading": point.heading, "ts": point.timestamp}


def single_payload(result: FootprintResult, avatar: str = "") -> dict:
    route = result.servers[0]
    return {
        "player_name": result.player.name or "未知",
        "avatar": avatar,
        "avatar_initial": str(result.player.name or "?").strip()[:1].upper() or "?",
        "tmp_id": result.player.tmp_id,
        "points": [point_payload(point) for point in route.points],
        "focus_points": [point_payload(point) for point in route.focus_points],
        "points_count": len(route.points),
        "distance_km": route.distance_km,
        "distance_scope": "daily_total" if route.distance_is_daily_total else "server",
        "map_type": legacy_map_type(route.profile),
        "server_label": route.label,
        "map_profile": map_profile_payload(route.profile),
        "tile_url_ets": "",
        "tile_url_promods": "",
    }


def combined_payload(result: FootprintResult, avatar: str = "") -> dict:
    groups = []
    for map_type in ("ets", "promods"):
        routes = [route for route in result.servers if legacy_map_type(route.profile) == map_type]
        if not routes:
            continue
        segments = [segment for route in routes for segment in route.segments]
        focus = max(segments, key=lambda segment: len(segment.points)).points
        groups.append(
            {
                "map_type": map_type,
                "title": "ProMods" if map_type == "promods" else "ETS2",
                "profile": map_profile_payload(routes[0].profile),
                "tile_url": "",
                "routes": [
                    {
                        "label": route.label,
                        "color": COLORS[route.label],
                        "points": [point_payload(point) for point in route.points],
                    }
                    for route in routes
                ],
                "focus_points": [point_payload(point) for point in focus],
            }
        )
    daily = next((route.distance_km for route in result.servers if route.distance_is_daily_total), None)
    total = daily if daily is not None else round(sum(route.distance_km for route in result.servers), 1)
    return {
        "map_groups": groups,
        "server_chips": [{"label": route.label, "color": COLORS[route.label]} for route in result.servers],
        "player_name": result.player.name or "未知",
        "avatar": avatar,
        "avatar_initial": str(result.player.name or "?").strip()[:1].upper() or "?",
        "tmp_id": result.player.tmp_id,
        "total_distance": total,
    }
