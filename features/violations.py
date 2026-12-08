"""TruckersMP player bans output."""

from ..core.exceptions import PluginError
from .astrbot_compat import AstrMessageEvent, MessageEventResult
from .shared import (
    _format_timestamp_to_beijing,
    _is_hidden_ban_expiry,
    _is_hidden_ban_reason,
    _is_permanent_ban_expiry,
)


class ViolationsMixin:
    @staticmethod
    def _ban_expiry(value) -> str:
        if _is_permanent_ban_expiry(value):
            return "永久"
        if _is_hidden_ban_expiry(value):
            return "该用户的封禁截止被隐藏"
        return _format_timestamp_to_beijing(str(value)) if value else "未知"

    async def tmpbans(self, event: AstrMessageEvent):
        tmp_id, error = await self._resolve_tmp_id_for_user_command(event, "查封禁")
        if error:
            yield MessageEventResult().message(error).use_t2i(False)
            return
        try:
            player, bans = await self.violation_service.history(tmp_id)
        except PluginError as exc:
            yield MessageEventResult().message(f"查询封禁记录失败: {exc}").use_t2i(False)
            return

        bans = sorted(bans, key=lambda ban: ban.time_added or "", reverse=True)
        ban_count = player.ban_count if player.ban_count is not None else len(bans)
        message = (
            "🚫 TMP 封禁记录\n"
            + "=" * 18
            + f"\n玩家: {player.name or '未知玩家'} (ID: {tmp_id})"
            + f"\n当前状态: {'封禁中' if player.is_ban else '正常'}"
            + f"\n历史封禁: {ban_count} 次"
        )
        if player.is_ban:
            message += f"\n当前封禁截止: {self._ban_expiry(player.ban_until)}"
        if not bans:
            if player.is_ban or ban_count > 0:
                message += "\n\n该用户的封禁记录被隐藏，暂无可公开的封禁详情。"
            else:
                message += "\n\n未查询到公开封禁记录。"
            yield MessageEventResult().message(message).use_t2i(False)
            return

        message += f"\n\n封禁详情（共 {len(bans)} 条）"
        for index, ban in enumerate(bans, 1):
            reason = str(ban.reason or "").strip()
            if not reason or _is_hidden_ban_reason(reason):
                reason = "该用户的封禁原因被隐藏"
            else:
                reason = await self._translate_text(reason)
            expiration = player.ban_until if ban.active and not ban.expiration else ban.expiration
            message += f"\n\n{index}. {'🔴 生效中' if ban.active else '⚪ 已结束'}"
            message += f"\n记录时间: {_format_timestamp_to_beijing(ban.time_added)}"
            message += f"\n封禁原因: {reason}"
            message += f"\n封禁截止: {self._ban_expiry(expiration)}"
            if ban.admin_name or ban.admin_id is not None:
                admin = ban.admin_name or "未知 GM"
                if ban.admin_id is not None:
                    admin += f" (ID: {ban.admin_id})"
                message += f"\n处理 GM: {admin}"
        yield MessageEventResult().message(message).use_t2i(False)
