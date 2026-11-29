from ..models.map import MapProfile


def map_profile_payload(profile: MapProfile) -> dict:
    info = profile.info
    world = 512 * (2**info.maxZoom)
    return {
        "tileUrl": f"{profile.base_url}/{profile.version}/{profile.game}/{profile.source}/{{z}}/{{x}}/{{y}}.png",
        "tileSize": 512,
        "bounds": {"x": world, "y": world},
        "minZoom": info.minZoom,
        "maxZoom": info.maxZoom,
        "extent": [info.x1, info.x2, info.y1, info.y2],
    }


def legacy_map_type(profile: MapProfile) -> str:
    return "promods" if profile.source.endswith("_Promods") else "ets"
