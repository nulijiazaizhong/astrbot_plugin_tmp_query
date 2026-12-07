"""Player footprint history and map output."""

import re

from ..core.exceptions import PluginError
from ..render.templates import COMBINED_FOOTPRINT_TEMPLATE, FOOTPRINT_TEMPLATE
from ..renderers.footprint import combined_payload, single_payload
from .astrbot_compat import AstrMessageEvent, Image, MessageEventResult, logger
from .shared import command_text


class FootprintMixin:
    def _parse_footprint_target(self, event: AstrMessageEvent):
        message = command_text(event)
        text_parts = []
        message_obj = getattr(event, "message_obj", None)
        for segment in getattr(message_obj, "message", None) or []:
            if isinstance(segment, dict):
                segment_type = str(segment.get("type") or "").lower()
                data = segment.get("data") if isinstance(segment.get("data"), dict) else {}
                text = segment.get("text") or data.get("text")
            else:
                segment_type = str(getattr(segment, "type", None) or "").lower()
                text = getattr(segment, "text", None)
            if segment_type != "at" and isinstance(text, str):
                text_parts.append(text)
        reconstructed = command_text(event, " ".join(text_parts)) if text_parts else ""
        if reconstructed.startswith("足迹"):
            message = reconstructed
        rest = message[2:].strip() if message.startswith("足迹") else message.strip()
        compact = re.sub(r"\s+", "", rest)
        server_token = None
        input_id = compact if compact.isdigit() else None
        if compact and not compact.isdigit():
            aliases = (
                "simulation1",
                "simulation2",
                "eupromods1",
                "promods1",
                "promods",
                "sim1",
                "sim2",
                "arcade",
                "arc1",
                "arc",
                "s1",
                "s2",
                "a",
                "p",
            )
            for alias in sorted(aliases, key=len, reverse=True):
                if compact.lower().startswith(alias):
                    suffix = compact[len(alias) :]
                    if not suffix or suffix.isdigit():
                        server_token, input_id = alias, suffix or None
                        break
            if server_token is None:
                tokens = rest.split()
                if tokens:
                    server_token = tokens[0]
                    input_id = next((token for token in tokens[1:] if token.isdigit()), None)
        return server_token, input_id

    async def tmptoday_footprint(self, event: AstrMessageEvent):
        server_token, input_id = self._parse_footprint_target(event)
        try:
            if input_id:
                tmp_id = await self.player_service.resolve_tmp_id(input_id)
            else:
                target = self._mentioned_user_id(event) or event.get_sender_id()
                key = f"{self._binding_key(event).split(':', 1)[0]}:{target}" if target else ""
                tmp_id = self._get_bound_tmp_id(key)
            if not tmp_id:
                yield MessageEventResult().message("请输入正确的玩家编号 TMP ID").use_t2i(False)
                return
            result = await self.footprint_service.query(tmp_id, server_token)
        except (PluginError, ValueError) as exc:
            yield MessageEventResult().message(f"查询今日足迹失败: {exc}").use_t2i(False)
            return
        if not result.servers:
            yield event.plain_result(
                "所有服务器暂无可用的今日足迹数据" if not server_token else "暂无可用的今日足迹数据"
            )
            return
        for error in result.errors:
            logger.warning(f"部分服务器足迹查询失败: {error}")
        try:
            if len(result.servers) == 1:
                payload = single_payload(result, self._normalize_avatar_url(result.player.avatar_url) or "")
                template = FOOTPRINT_TEMPLATE
            else:
                payload = combined_payload(result, self._normalize_avatar_url(result.player.avatar_url) or "")
                template = COMBINED_FOOTPRINT_TEMPLATE
            url = await self.html_render(
                template,
                payload,
                options={"type": "jpeg", "quality": 92, "full_page": True, "timeout": 8000, "animations": "disabled"},
            )
            if isinstance(url, str) and url:
                yield event.chain_result([Image.fromURL(url)])
                return
        except Exception as exc:
            logger.warning(f"足迹图片渲染失败，回退为文本: {exc}")
        labels = "、".join(route.label for route in result.servers)
        points = sum(len(route.points) for route in result.servers)
        message = f"📍 足迹\n玩家: {result.player.name or '未知'} (ID:{tmp_id})\n服务器: {labels}\n点位数: {points}"
        if result.errors:
            message += "\n部分服务器查询失败，详见插件日志"
        yield event.plain_result(message)
