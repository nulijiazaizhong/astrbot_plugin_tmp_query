"""Player location queries and map output."""

from ..core.exceptions import PlayerOfflineError, PluginError, UnsupportedFeatureError
from ..renderers.map import legacy_map_type, map_profile_payload
from ..render.templates import LOCATION_TEMPLATE
from .astrbot_compat import AstrMessageEvent, Image, MessageEventResult, logger


class LocationMixin:
    async def tmplocate(self, event: AstrMessageEvent):
        tmp_id, error = await self._resolve_tmp_id_for_user_command(event, "定位")
        if error:
            yield MessageEventResult().message(error).use_t2i(False)
            return
        try:
            result = await self.location_service.locate(tmp_id)
        except PlayerOfflineError as exc:
            yield event.plain_result(str(exc))
            return
        except (UnsupportedFeatureError, PluginError, ValueError) as exc:
            yield event.plain_result(f"查询失败: {exc}")
            return

        online = result.online
        players = [
            {"tmpId": str(item.tmp_id), "axisX": item.axis_x, "axisY": item.axis_y} for item in result.nearby_players
        ]
        players.append({"tmpId": tmp_id, "axisX": online.axis_x, "axisY": online.axis_y})
        map_type = legacy_map_type(result.profile)
        direction = f"正在向{result.direction}行驶" if result.direction else None
        map_data = {
            "server_name": result.server_name or f"服务器 {online.server_id}",
            "location_name": result.location or "未知位置",
            "player_name": result.player.name or "未知",
            "me_id": tmp_id,
            "players": players,
            "min_x": online.axis_x - 4000,
            "max_x": online.axis_x + 4000,
            "min_y": online.axis_y - 2500,
            "max_y": online.axis_y + 2500,
            "avatar": self._normalize_avatar_url(result.player.avatar_url) or "",
            "avatar_initial": str(result.player.name or "?").strip()[:1].upper() or "?",
            "nearby_count": len(result.nearby_players),
            "location_line": result.location or "未知位置",
            "direction_text": direction,
            "server_id": online.server_id,
            "center_x": online.axis_x,
            "center_y": online.axis_y,
            "tile_url_ets": "",
            "tile_url_promods": "",
            "map_profiles": {map_type: map_profile_payload(result.profile)},
        }
        try:
            url = await self.html_render(
                LOCATION_TEMPLATE,
                map_data,
                options={"type": "jpeg", "quality": 92, "full_page": True, "timeout": 8000, "animations": "disabled"},
            )
            if isinstance(url, str) and url:
                yield event.chain_result([Image.fromURL(url)])
                return
        except Exception as exc:
            logger.warning(f"定位图片生成失败，回退文字: {exc}", exc_info=True)
        message = (
            f"玩家实时定位\n玩家名称: {result.player.name or '未知'}\nTMP编号: {tmp_id}"
            f"\n服务器: {map_data['server_name']}\n位置: {map_data['location_line']}"
        )
        if direction:
            message += f"\n状态: {direction}"
        yield event.plain_result(message)
