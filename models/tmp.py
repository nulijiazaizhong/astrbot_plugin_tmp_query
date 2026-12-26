from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ._parse import parse_model


class ApiModel:
    @classmethod
    def from_dict(cls, payload: dict[str, Any]):
        return parse_model(cls, payload)


def _alias(name: str) -> dict[str, str]:
    return {"alias": name}


@dataclass(frozen=True)
class Player(ApiModel):
    tmp_id: int = field(metadata=_alias("tmpId"))
    name: str | None = None
    avatar_url: str | None = None
    small_avatar_url: str | None = None
    register_time: str | None = None
    steam_id: str | None = None
    group_name: str | None = None
    group_color: str | None = None
    mileage: int | None = None
    today_mileage: int | None = None
    last_online_time: str | None = None
    is_join_vtc: bool | None = None
    vtc_member_id: int | None = None
    vtc_id: int | None = None
    vtc_name: str | None = None
    vtc_role: str | None = None
    vtc_join_time: str | None = None
    is_ban: bool | None = field(default=None, metadata=_alias("isBan"))
    ban_until: str | None = None
    ban_count: int | None = None
    ban_reason: str | None = None
    ban_reason_zh: str | None = None
    ban_hide: bool | None = None
    is_sponsor: bool | None = None
    sponsor_amount: int | None = None
    sponsor_cumulative_amount: int | None = None
    sponsor_level_color: str | None = None
    sponsor_hide: bool | None = None


@dataclass(frozen=True)
class PlayerBan(ApiModel):
    expiration: str | None = None
    time_added: str | None = None
    reason: str | None = None
    active: bool = False
    admin_name: str | None = None
    admin_id: int | None = field(default=None, metadata=_alias("adminID"))


@dataclass(frozen=True)
class PlayerMileage(ApiModel):
    tmp_id: int = field(metadata=_alias("tmpId"))
    tmp_name: str | None = None
    server_id: int | None = None
    axis_x: int | None = None
    axis_y: int | None = None
    heading: float | None = None
    distance: int | None = None
    today_distance: int | None = None
    last_online_time: str | None = None


@dataclass(frozen=True)
class ServerPlayerHistory(ApiModel):
    player_count: int | None = None
    update_time: str | None = None


@dataclass(frozen=True)
class Server(ApiModel):
    server_id: int = field(metadata=_alias("serverId"))
    server_ip: str | None = None
    server_port: int | None = None
    server_name: str | None = None
    short_name: str | None = None
    is_online: bool | None = None
    player_count: int | None = None
    queue_count: int | None = None
    max_player: int | None = None
    speed_limiter_enable: bool | int | None = None
    collisions_enable: bool | None = None
    police_car_enable: bool | None = None
    afk_enable: bool | None = None
    update_time: str | None = None
    player_history: list[ServerPlayerHistory] | None = None


@dataclass(frozen=True)
class Vtc(ApiModel):
    vtc_id: int = field(metadata=_alias("vtcId"))
    name: str | None = None
    level: int | None = None
    owner_tmp_id: int | None = None
    logo_url: str | None = None
    cover_url: str | None = None
    member_count: int | None = None
    create_time: str | None = None
    owner_username: str | None = None
    slogan: str | None = None
    tag: str | None = None
    information: str | None = None
    rules: str | None = None
    requirements: str | None = None
    website: str | None = None
    socials: dict[str, str | None] | None = None
    games: dict[str, bool] | None = None
    dlcs: dict[str, str] | None = None
    recruitment: str | None = None
    language: str | None = None
    languages: list[str] | None = None
    verified: bool | None = None
    validated: bool | None = None


@dataclass(frozen=True)
class VtcRole(ApiModel):
    id: int
    name: str | None = None
    order: int | None = None
    color: str | None = None
    owner: bool = False
    created_at: str | None = None
    updated_at: str | None = None


@dataclass(frozen=True)
class VtcMember(ApiModel):
    tmp_id: int = field(metadata=_alias("tmpId"))
    member_id: int | None = None
    name: str | None = None
    role: str | None = None
    is_owner: bool | None = None
    join_date: str | None = None
    avatar_url: str | None = None
    steam_id: str | None = None
    roles: list[VtcRole] = field(default_factory=list)
    role_id: int | None = None


@dataclass(frozen=True)
class MapPlayer(ApiModel):
    tmp_id: int = field(metadata=_alias("tmpId"))
    tmp_name: str | None = None
    server_player_id: int | None = None
    server_id: int | None = None
    axis_x: int | None = None
    axis_y: int | None = None
    heading: float | None = None
    update_time: str | None = None


@dataclass(frozen=True)
class TruckyOnlineStatus(ApiModel):
    online: bool
    error: bool | None = None
    name: str | None = None
    x: float | None = None
    y: float | None = None
    mp_id: int | None = None
    p_id: int | None = None
    time: int | None = None
    server: int | None = None
    server_details: dict[str, Any] = field(default_factory=dict)
    location: dict[str, Any] | None = None


@dataclass(frozen=True)
class MapMarker(ApiModel):
    id: str
    parent_id: str | None = None
    name: str | None = None
    map_type: int | None = None
    type: int | None = None
    axis_x: float | None = None
    axis_y: float | None = None
    icon_url: str | None = None


@dataclass(frozen=True)
class MapPlayerHistory(ApiModel):
    tmp_id: int = field(metadata=_alias("tmpId"))
    server_id: int | None = None
    axis_x: int | None = None
    axis_y: int | None = None
    heading: float | None = None
    distance: int | None = None
    update_time: str | None = None


@dataclass(frozen=True)
class MileageRanking(ApiModel):
    tmp_id: int = field(metadata=_alias("tmpId"))
    tmp_name: str | None = None
    distance: int | None = None
    ranking: int | None = None


@dataclass(frozen=True)
class News(ApiModel):
    id: str
    slug: str
    source: str
    source_name: str
    title: str
    description: str
    image: str
    link: str
    article_url: str
    share_url: str
    published_at: str
    author: str | None = None
    categories: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Dlc(ApiModel):
    app_id: int = field(metadata=_alias("appId"))
    name: str | None = None
    type: int | None = None
    description: str | None = None
    header_image_url: str | None = None
    background_image_url: str | None = None
    original_price: int | None = None
    final_price: int | None = None
    discount: int | None = None


@dataclass(frozen=True)
class TrafficLocation(ApiModel):
    name: str
    country: str | None = None
    players: int = 0
    new_severity: str | None = None


@dataclass(frozen=True)
class TrafficArea(ApiModel):
    country: str
    locations: list[TrafficLocation] = field(default_factory=list)


@dataclass(frozen=True)
class ServerTime(ApiModel):
    game_time: str


@dataclass(frozen=True)
class TmpVersion(ApiModel):
    tmp_version: str | None = None
    support_game_version: str | None = field(default=None, metadata=_alias("supportETS2GameVersion"))
    support_ats_game_version: str | None = field(default=None, metadata=_alias("supportATSGameVersion"))
    official_ets2_game_version: str | None = field(default=None, metadata=_alias("officialETS2GameVersion"))
    official_ats_game_version: str | None = field(default=None, metadata=_alias("officialATSGameVersion"))
