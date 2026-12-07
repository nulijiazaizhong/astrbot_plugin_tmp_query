"""Player lookup, activity, and profile queries."""

import re
from typing import Any

from ..core.exceptions import PlayerNotFoundError, PluginError, UnsupportedFeatureError
from .astrbot_compat import AstrMessageEvent, Image, MessageEventResult, Plain
from .shared import (
    _format_timestamp_to_beijing,
    _format_timestamp_to_readable,
    _is_permanent_ban_expiry,
    command_text,
)


class PlayerMixin:
    async def _get_tmp_id_from_steam_id(self, steam_id: str) -> str:
        return await self.player_service.resolve_tmp_id(steam_id)

    async def _get_player_info(self, tmp_id: str) -> dict[str, Any]:
        player = await self.tmp_api.player_info(int(tmp_id))
        return {
            "id": player.tmp_id,
            "name": player.name,
            "avatar": player.avatar_url,
            "smallAvatar": player.small_avatar_url,
            "joinDate": player.register_time,
            "steamID64": player.steam_id,
            "groupName": player.group_name,
            "banned": player.is_ban,
            "bannedUntil": player.ban_until,
            "bansCount": player.ban_count,
            "banReason": player.ban_reason,
            "banReasonZh": player.ban_reason_zh,
            "lastOnline": player.last_online_time,
            "mileage": player.mileage,
            "todayMileage": player.today_mileage,
            "vtc": {"id": player.vtc_id, "name": player.vtc_name, "role": player.vtc_role},
            "patreon": {
                "active": player.is_sponsor,
                "currentPledge": player.sponsor_amount,
                "lifetimePledge": player.sponsor_cumulative_amount,
            },
        }

    async def _get_player_stats(self, tmp_id: str) -> dict[str, Any]:
        player = await self.tmp_api.player_info(int(tmp_id))
        return {
            "total_km": (player.mileage or 0) / 1000,
            "daily_km": (player.today_mileage or 0) / 1000,
            "avatar_url": player.avatar_url,
            "last_online": player.last_online_time,
            "vtcRole": player.vtc_role,
        }

    async def _get_online_status(self, tmp_id: str) -> dict[str, Any]:
        result = await self.player_service.query(tmp_id)
        if result.online is None:
            return {"online": False}
        return {
            "online": True,
            "serverName": result.server_name,
            "serverId": result.online.server_id,
            "x": result.online.axis_x,
            "y": result.online.axis_y,
            "heading": result.online.heading,
            "city": {"name": result.location or "未知位置"},
        }

    @staticmethod
    def _mentioned_user_id(event: AstrMessageEvent) -> str | None:
        ignored = {"qq_official", "all"}
        get_self_id = getattr(event, "get_self_id", None)
        if callable(get_self_id) and get_self_id() is not None:
            ignored.add(str(get_self_id()).strip())
        message_obj = getattr(event, "message_obj", None)
        for segment in getattr(message_obj, "message", None) or []:
            if isinstance(segment, dict):
                fields = segment
            else:
                fields = {key: getattr(segment, key, None) for key in ("type", "data", "qq", "user_id", "id")}
            nested = fields.get("data") if isinstance(fields.get("data"), dict) else {}
            raw_type = fields.get("type")
            segment_type = str(getattr(raw_type, "value", raw_type) or "").lower()
            is_at = segment_type in {"at", "componenttype.at"} or (raw_type is None and fields.get("qq"))
            if not is_at:
                continue
            for source in (fields, nested):
                uid = source.get("qq") or source.get("user_id") or source.get("id")
                if uid is not None and (uid := str(uid).strip()):
                    if uid not in ignored:
                        return uid
                    break
        raw_message = str(getattr(event, "message_str", "") or "")
        for pattern in (
            r"<@!?([A-Za-z0-9_-]+)>",
            r'<qqbot-at-user\s+id="([A-Za-z0-9_-]+)"\s*/>',
            r"\[CQ:at,qq=([A-Za-z0-9_-]+)(?:,[^\]]*)?\]",
        ):
            for match in re.finditer(pattern, raw_message):
                uid = match.group(1).strip()
                if uid and uid not in ignored:
                    return uid
        return None

    async def _resolve_tmp_id_for_user_command(self, event: AstrMessageEvent, command_name: str):
        message = command_text(event)
        match = re.search(rf"{re.escape(command_name)}\s*(\d+)?", message)
        try:
            if match and match.group(1):
                return await self.player_service.resolve_tmp_id(match.group(1)), None
            target = self._mentioned_user_id(event) or event.get_sender_id()
            key = f"{self._binding_key(event).split(':', 1)[0]}:{target}" if target else ""
            tmp_id = self._get_bound_tmp_id(key)
            if tmp_id:
                return tmp_id, None
            return None, f"请先绑定账号，或使用 {command_name} [TMP ID]"
        except (UnsupportedFeatureError, ValueError) as exc:
            return None, str(exc)

    def _format_player_body(self, tmp_id: str, result) -> str:
        player = result.player

        def section(title: str, lines: list[str]) -> str:
            return "\n".join(
                [title, *(f"  {'└' if index == len(lines) - 1 else '├'} {line}" for index, line in enumerate(lines))]
            )

        profile_lines = [f"玩家名称：{player.name or '未知'}", f"TMP ID：{tmp_id}"]
        if player.steam_id:
            profile_lines.append(f"Steam ID：{player.steam_id}")
        profile_lines.extend(
            [
                f"注册时间：{_format_timestamp_to_beijing(player.register_time) if player.register_time else '未知'}",
                f"账号分组：{player.group_name or '玩家'}",
            ]
        )
        sections = [section("  👤 玩家信息", profile_lines)]

        if player.vtc_name:
            vtc_lines = [f"所属车队：{player.vtc_name}"]
            if player.vtc_id is not None:
                vtc_lines.append(f"车队 ID：{player.vtc_id}")
            if player.vtc_member_id is not None:
                vtc_lines.append(f"车队成员 ID：{player.vtc_member_id}")
            if player.vtc_join_time:
                vtc_lines.append(f"加入时间：{_format_timestamp_to_beijing(player.vtc_join_time)}")
            if player.vtc_role:
                vtc_lines.append(f"车队职位：{player.vtc_role}")
            sections.append(section("  🏢 车队信息", vtc_lines))

        game_lines = []
        if player.is_sponsor or (player.sponsor_cumulative_amount or 0) > 0:
            if (player.sponsor_amount or 0) > 0:
                game_lines.append(f"当前赞助：{(player.sponsor_amount or 0) // 100} 美元")
            if (player.sponsor_cumulative_amount or 0) > 0:
                game_lines.append(f"历史赞助：{(player.sponsor_cumulative_amount or 0) // 100} 美元")
            game_lines.append(f"赞助可见性：{'隐藏' if player.sponsor_hide else '公开'}")
        if (player.mileage or 0) > 0:
            game_lines.append(f"历史里程：{player.mileage / 1000:.2f} km")
        if (player.today_mileage or 0) > 0:
            game_lines.append(f"今日里程：{player.today_mileage / 1000:.2f} km")
        if game_lines:
            sections.append(section("  📈 游戏数据", game_lines))

        status_lines = []
        if result.online:
            status_lines.append("在线状态：🟢 在线")
            status_lines.append(f"所在服务器：{result.server_name or result.online.server_id}")
            status_lines.append(f"所在位置：{result.location or '未知位置'}")
        else:
            status_lines.append("在线状态：⚫ 离线")
            if player.last_online_time:
                status_lines.append(f"上次在线：{_format_timestamp_to_readable(player.last_online_time)}")
        status_lines.append(f"当前封禁：{'🔴 已封禁' if player.is_ban else '🟢 未封禁'}")
        if player.is_ban:
            reason = player.ban_reason_zh or player.ban_reason
            status_lines.append(f"封禁原因：{'该用户的封禁原因被隐藏' if player.ban_hide or not reason else reason}")
            if _is_permanent_ban_expiry(player.ban_until) or player.ban_until is None:
                status_lines.append("封禁截止：永久封禁")
            else:
                status_lines.append(f"封禁截止：{_format_timestamp_to_beijing(str(player.ban_until))}")
        status_lines.append(f"历史封禁：{player.ban_count or 0} 次")
        sections.append(section("  🛡️ 账号状态", status_lines))

        return (
            "╭────── 🚛 TruckersMP 玩家档案 ──────╮\n\n"
            + "\n\n".join(sections)
            + "\n\n╰──── TruckersMP Player Profile ────╯"
        )

    async def tmpquery(self, event: AstrMessageEvent):
        message = command_text(event)
        match = re.search(r"(?:查询|查)\s*(\d+)", message)
        try:
            if match:
                tmp_id = await self.player_service.resolve_tmp_id(match.group(1))
            else:
                target = self._mentioned_user_id(event) or event.get_sender_id()
                key = f"{self._binding_key(event).split(':', 1)[0]}:{target}" if target else ""
                tmp_id = self._get_bound_tmp_id(key)
            if not tmp_id:
                yield MessageEventResult().message("请输入正确的玩家编号 TMP ID").use_t2i(False)
                return
            result = await self.player_service.query(tmp_id)
        except (UnsupportedFeatureError, PlayerNotFoundError, PluginError, ValueError) as exc:
            yield event.plain_result(str(exc))
            return

        body = self._format_player_body(tmp_id, result)
        components = []
        if self._cfg_bool("display", "query_show_avatar_enable", True):
            avatar_url = self._normalize_avatar_url(result.player.avatar_url)
            if avatar_url:
                components.append(Image.fromURL(avatar_url))
        components.append(Plain(body))
        result = MessageEventResult()
        result.chain = components
        yield result.use_t2i(False)
