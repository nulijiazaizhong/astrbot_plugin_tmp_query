"""TruckersMP VTC profiles."""

import re

from ..core.exceptions import PluginError
from .astrbot_compat import AstrMessageEvent, MessageEventResult
from .shared import _format_timestamp_to_beijing, command_text


class VtcMixin:
    async def _get_vtc_detail(self, vtc_id: str):
        return await self.vtc_service.detail(vtc_id)

    async def tmpvtc_info(self, event: AstrMessageEvent):
        match = re.search(r"vtc\s*(\d+)", command_text(event), flags=re.IGNORECASE)
        if not match:
            yield MessageEventResult().message("用法: vtc [VTC ID]").use_t2i(False)
            return
        try:
            detail = await self.vtc_service.detail(match.group(1))
        except PluginError as exc:
            yield event.plain_result(str(exc))
            return
        levels = {1: "普通", 2: "橙名", 3: "红名"}
        message = f"车队名称: {detail.name or '未命名车队'}\n"
        message += f"VTC ID: {detail.vtc_id}\n"
        message += f"认证等级: {levels.get(detail.level, '未知')}\n"
        if detail.owner_tmp_id is not None:
            message += f"车主 TMP ID: {detail.owner_tmp_id}\n"
        message += f"成员数量: {detail.member_count or 0} 人\n"
        message += f"成立时间: {_format_timestamp_to_beijing(detail.create_time) if detail.create_time else '未知'}\n"
        if detail.logo_url:
            message += f"队徽: {detail.logo_url}\n"
        if detail.cover_url:
            message += f"封面: {detail.cover_url}\n"
        message += "注: 当前 接口 未提供车队标签、招募状态、简介、规则、网站和社交链接。"
        yield event.plain_result(message)
