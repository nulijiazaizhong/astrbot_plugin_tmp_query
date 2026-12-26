"""TruckersMP event details and server time."""

import re
from datetime import datetime

from ..core.exceptions import PluginError
from ..models.event import Event
from .astrbot_compat import AstrMessageEvent, MessageEventResult
from .shared import _format_timestamp_to_beijing, command_text


class EventsMixin:
    @staticmethod
    def _event_route_payload(event) -> dict:
        return {
            "departure": {"city": event.departure.city, "location": event.departure.location},
            "arrive": {"city": event.arrive.city, "location": event.arrive.location},
        }

    async def tmpserver_time(self, event: AstrMessageEvent):
        try:
            result = await self.event_service.game_time()
            game_time = datetime.fromisoformat(result.game_time.replace("Z", "+00:00"))
        except (PluginError, ValueError) as exc:
            yield event.plain_result(f"查询服务器时间失败: {exc}")
            return
        yield event.plain_result(f"当前服务器时间: {game_time:%H:%M}")

    async def tmpevent_detail(self, event: AstrMessageEvent):
        match = re.search(r"活动\s*(\d+)", command_text(event))
        if not match:
            yield MessageEventResult().message("用法: 活动 [活动ID]").use_t2i(False)
            return
        try:
            detail = await self.event_service.event_detail(match.group(1))
        except (PluginError, ValueError) as exc:
            yield event.plain_result(str(exc))
            return

        yield event.plain_result(self._format_event_detail(detail))

    def _format_event_detail(self, detail: Event) -> str:
        game_label = "欧卡2" if detail.game == "ETS2" else "美卡" if detail.game == "ATS" else detail.game or "未知"
        event_type = self._translate_event_type({"key": detail.event_type.key, "name": detail.event_type.name})
        server_name = (
            "待定" if (detail.server.name or "").lower() == "to be determined" else detail.server.name or "待定"
        )
        message = f"活动名称: {detail.name or '未命名活动'}\n"
        message += f"活动 ID: {detail.id}\n活动类型: {event_type}\n游戏: {game_label}\n"
        message += f"服务器: {server_name}\n语言: {self._translate_language(detail.language)}\n"
        message += f"集合时间: {_format_timestamp_to_beijing(detail.meetup_at) if detail.meetup_at else '未知'}\n"
        message += f"开始时间: {_format_timestamp_to_beijing(detail.start_at) if detail.start_at else '未知'}\n"
        message += f"路线: {self._format_event_route(self._event_route_payload(detail))}\n"
        if detail.user.username:
            message += f"主办玩家: {detail.user.username}"
            if detail.user.id is not None:
                message += f" (ID: {detail.user.id})"
            message += "\n"
        if detail.vtc.name:
            message += f"主办车队: {detail.vtc.name}"
            if detail.vtc.id is not None:
                message += f" (VTC ID: {detail.vtc.id})"
            message += "\n"
        message += (
            f"参加情况: 已确认 {detail.attendances.confirmed or 0} 人"
            f" | 待定 {detail.attendances.unsure or 0} 人 | 车队 {detail.attendances.vtcs or 0} 个\n"
        )
        description = self._clean_tmp_text(detail.description, limit=1200)
        rules = self._clean_tmp_text(detail.rule, limit=1200)
        if description:
            message += f"\n活动简介:\n{description}\n"
        if rules:
            message += f"\n活动规则:\n{rules}\n"
        link = detail.external_link or detail.url
        if link:
            message += f"\n活动链接: {link}"
        return message.rstrip()
