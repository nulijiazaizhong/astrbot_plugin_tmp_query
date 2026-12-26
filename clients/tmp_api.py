from __future__ import annotations

import asyncio
import json
from datetime import datetime
from typing import Any
from urllib.parse import urlencode, urlsplit

from ..config.settings import TMPAPISettings
from ..core.exceptions import (
    HttpStatusError,
    PlayerNotFoundError,
    ResponseFormatError,
    ServerNotFoundError,
    TmpApiBusinessError,
    TranslationServiceError,
    VtcNotFoundError,
)
from ..core.http import HttpClient
from ..models._parse import parse_models
from ..models.event import Event
from ..models.tmp import (
    Dlc,
    MapMarker,
    MapPlayer,
    MapPlayerHistory,
    MileageRanking,
    News,
    Player,
    PlayerBan,
    PlayerMileage,
    Server,
    ServerTime,
    TmpVersion,
    TrafficArea,
    TruckyOnlineStatus,
    VtcMember,
)
from ..models.vtc import VtcCollection, VtcDetails
from ..utils.time import BEIJING_TZ


class TMPAPIClient:
    API_PREFIX = "/api/v1"

    def __init__(self, http: HttpClient, settings: TMPAPISettings):
        self.http = http
        self.settings = settings
        self._semaphore = asyncio.Semaphore(settings.concurrency)

    def _request_path(self, path: str) -> str:
        if path.startswith(self.API_PREFIX + "/"):
            return path
        base_path = urlsplit(self.settings.base_url).path.rstrip("/")
        return path if base_path.endswith(self.API_PREFIX) else self.API_PREFIX + path

    async def _get(
        self, path: str, params: dict[str, Any] | None = None, *, versioned: bool = True, raw: bool = False
    ) -> Any:
        query = {key: value for key, value in (params or {}).items() if value is not None}
        path = self._request_path(path) if versioned else path
        logger = getattr(self.http, "logger", None)
        if logger:
            request_url = self.settings.base_url + path
            if query:
                request_url += "?" + urlencode(query, doseq=True)
            logger.debug(f"接口 请求地址: GET {request_url}")
        async with self._semaphore:
            try:
                response = await self.http.request(
                    "GET",
                    self.settings.base_url,
                    path,
                    params=query,
                    headers=self.settings.auth_headers(),
                )
            except HttpStatusError as exc:
                if not exc.body:
                    raise
                try:
                    payload = json.loads(exc.body.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    raise exc
                return payload if raw else self._unwrap(payload, exc.status)
        return response.json() if raw else self._unwrap(response.json(), response.status)

    def _unwrap(self, payload: Any, http_status: int) -> Any:
        if not isinstance(payload, dict):
            raise ResponseFormatError("接口 响应必须是 R 对象")
        code = payload.get("code")
        if not isinstance(code, int) or isinstance(code, bool):
            raise ResponseFormatError("接口 响应缺少整数 code")
        logger = getattr(self.http, "logger", None)
        if logger:
            logger.debug(f"接口 响应: HTTP={http_status} code={code}")
        if code != 200:
            message = str(payload.get("msg") or "未知错误")
            error_type = {
                10001: PlayerNotFoundError,
                10002: VtcNotFoundError,
                10003: TranslationServiceError,
                10005: ServerNotFoundError,
            }.get(code, TmpApiBusinessError)
            raise error_type(code, message)
        return payload.get("data")

    async def _health(self, path: str) -> dict[str, Any]:
        data = await self._get(path, versioned=False, raw=True)
        if not isinstance(data, dict):
            raise ResponseFormatError("健康检查响应必须是 JSON 对象")
        return data

    async def health(self) -> dict[str, Any]:
        return await self._health("/health")

    async def ready(self) -> dict[str, Any]:
        return await self._health("/ready")

    @staticmethod
    def _positive_id(value: int, name: str = "tmpId") -> int:
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            raise ValueError(f"{name} 必须是正整数")
        return value

    async def player_info(self, tmp_id: int) -> Player:
        self._positive_id(tmp_id)
        return Player.from_dict(await self._get("/player/info", {"tmpId": tmp_id}))

    async def player_info_by_steam(self, steam_id: str) -> Player:
        return Player.from_dict(await self._get("/player/info", {"steamId": steam_id}))

    async def player_bans(self, tmp_id: int) -> list[PlayerBan]:
        self._positive_id(tmp_id)
        return parse_models(PlayerBan, await self._get("/player/banList", {"tmpId": tmp_id}))

    async def player_mileage(self, tmp_ids: list[int]) -> list[PlayerMileage]:
        ids = [self._positive_id(value) for value in tmp_ids]
        data = await self._get("/player/mileage", {"tmpIdList": ",".join(map(str, ids))})
        return parse_models(PlayerMileage, data)

    async def server_list(self, is_online: bool | None = None) -> list[Server]:
        return parse_models(Server, await self._get("/api/v1/server/list", {"isOnline": is_online}))

    async def server_info(self, server_id: int) -> Server:
        self._positive_id(server_id, "serverId")
        return Server.from_dict(await self._get("/server/info", {"serverId": server_id}))

    async def server_time(self) -> ServerTime:
        return ServerTime.from_dict(await self._get("/server/time"))

    async def traffic(self, game: str, server: str) -> list[TrafficArea]:
        return parse_models(TrafficArea, await self._get("/traffic", {"game": game, "server": server}))

    async def vtc_list(self) -> VtcCollection:
        return VtcCollection.from_dict(await self._get("/vtc/list"))

    async def vtc_info(
        self,
        vtc_id: int,
        *,
        include: str | None = None,
        news_id: int | None = None,
        role_id: int | None = None,
        member_id: int | None = None,
        event_id: int | None = None,
    ) -> VtcDetails:
        params: dict[str, int | str] = {"vtcId": self._positive_id(vtc_id, "vtcId")}
        sections = {"news", "roles", "members", "events", "attending", "partners"}
        requested = set()
        if include is not None:
            parts = [part.strip() for part in include.split(",")]
            if set(parts) - sections - {"all"}:
                raise ValueError("include 仅支持 all、news、roles、members、events、attending、partners")
            params["include"] = ",".join(parts)
            requested.update(sections if "all" in parts else parts)
        for key, value, field in (
            ("newsId", news_id, "article"),
            ("roleId", role_id, "role"),
            ("memberId", member_id, "member"),
            ("eventId", event_id, "event"),
        ):
            if value is not None:
                params[key] = self._positive_id(value, key)
                requested.add(field)
        detail = VtcDetails.from_dict(await self._get("/vtc/info", params))
        for field in requested:
            if getattr(detail, field) is None:
                raise ResponseFormatError(f"VTC 接口未返回 {field}，请检查接口版本")
        return detail

    async def vtc_members(self, vtc_id: int) -> list[VtcMember]:
        self._positive_id(vtc_id, "vtcId")
        return parse_models(VtcMember, await self._get("/vtc/memberAll", {"vtcId": vtc_id}))

    async def event_detail(self, event_id: int) -> Event:
        self._positive_id(event_id, "eventId")
        return Event.from_dict(await self._get(f"/events/{event_id}"))

    async def online_player(self, player_id: int) -> TruckyOnlineStatus:
        self._positive_id(player_id, "playerID")
        return TruckyOnlineStatus.from_dict(await self._get("/map/online", {"playerID": player_id}))

    async def map_player_list(
        self,
        *,
        server_id: int | None = None,
        tmp_name: str | None = None,
        tmp_id: int | None = None,
        tmp_id_list: list[int] | None = None,
        a_axis_x: int | None = None,
        a_axis_y: int | None = None,
        b_axis_x: int | None = None,
        b_axis_y: int | None = None,
    ) -> list[MapPlayer]:
        params = {
            "serverId": self._positive_id(server_id, "serverId") if server_id is not None else None,
            "tmpName": tmp_name,
            "tmpId": self._positive_id(tmp_id) if tmp_id is not None else None,
            "tmpIdList": ",".join(str(self._positive_id(value)) for value in tmp_id_list)
            if tmp_id_list is not None
            else None,
            "aAxisX": a_axis_x,
            "aAxisY": a_axis_y,
            "bAxisX": b_axis_x,
            "bAxisY": b_axis_y,
        }
        return parse_models(MapPlayer, await self._get("/map/playerList", params))

    async def map_marker(
        self,
        map_type: int,
        *,
        parent_id: int | None = None,
        name: str | None = None,
        marker_type: int | None = None,
        a_axis_x: float | None = None,
        a_axis_y: float | None = None,
        b_axis_x: float | None = None,
        b_axis_y: float | None = None,
    ) -> list[MapMarker]:
        if map_type not in {1, 2}:
            raise ValueError("mapType 只能为 1(ETS) 或 2(ProMods)")
        params = {
            "mapType": map_type,
            "parentId": parent_id,
            "name": name,
            "type": marker_type,
            "aAxisX": a_axis_x,
            "aAxisY": a_axis_y,
            "bAxisX": b_axis_x,
            "bAxisY": b_axis_y,
        }
        return parse_models(MapMarker, await self._get("/map/marker", params))

    @staticmethod
    def _history_timestamp(value: str) -> float:
        try:
            parsed = datetime.strptime(value, "%Y-%m-%d %H:%M:%S").replace(tzinfo=BEIJING_TZ)
        except ValueError:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=BEIJING_TZ)
        return parsed.timestamp()

    async def player_history(
        self, tmp_id: int, server_id: int, start_time: str, end_time: str
    ) -> list[MapPlayerHistory]:
        self._positive_id(tmp_id)
        self._positive_id(server_id, "serverId")
        if self._history_timestamp(end_time) < self._history_timestamp(start_time):
            raise ValueError("endTime 不能早于 startTime")
        params = {"tmpId": tmp_id, "serverId": server_id, "startTime": start_time, "endTime": end_time}
        return parse_models(MapPlayerHistory, await self._get("/map/playerHistory", params))

    async def mileage_ranking(
        self,
        ranking_type: int,
        *,
        tmp_id: int | None = None,
        ranking_count: int | None = None,
    ) -> list[MileageRanking]:
        if ranking_type not in {1, 2}:
            raise ValueError("rankingType 只能为 1(总里程) 或 2(今日里程)")
        if ranking_count is not None and not (1 <= ranking_count <= 100):
            raise ValueError("rankingCount 必须在 1..100")
        params = {
            "rankingType": ranking_type,
            "tmpId": self._positive_id(tmp_id) if tmp_id is not None else None,
            "rankingCount": ranking_count,
        }
        return parse_models(MileageRanking, await self._get("/statistics/mileageRankingList", params))

    async def dlc_list(self, dlc_type: int | None = None) -> list[Dlc]:
        if dlc_type is not None and dlc_type not in {0, 1, 2, 3, 4, 5, 6}:
            raise ValueError("DLC type 必须在 0..6")
        return parse_models(Dlc, await self._get("/dlc/list", {"type": dlc_type}))

    async def news_list(self, source: str | None = None, limit: int = 10) -> list[News]:
        if source is not None and source not in {"scs", "truckersmp"}:
            raise ValueError("资讯 source 仅支持 scs、truckersmp")
        if not 1 <= limit <= 100:
            raise ValueError("资讯 limit 必须在 1..100")
        return parse_models(News, await self._get("/news/list", {"source": source, "limit": limit}))

    async def tmp_version(self) -> TmpVersion:
        return TmpVersion.from_dict(await self._get("/other/tmpVersion"))

    async def translate(self, text: str) -> str:
        text = text.strip()
        if not text:
            raise ValueError("翻译文本不能为空")
        if len(text.encode("utf-8")) > 5000:
            raise ValueError("翻译文本不能超过 5000 字节")
        data = await self._get("/other/translation", {"text": text})
        if not isinstance(data, str):
            raise ResponseFormatError("翻译 data 必须是字符串")
        return data
