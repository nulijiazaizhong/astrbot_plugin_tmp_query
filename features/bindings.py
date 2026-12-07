"""TMP account binding commands and persistence."""

import re
from typing import Any

from ..core.exceptions import PlayerNotFoundError, PluginError, UnsupportedFeatureError
from .astrbot_compat import AstrMessageEvent, MessageEventResult
from .shared import command_text


class BindingMixin:
    def _load_bindings(self, *, strict: bool = False) -> dict[str, Any]:
        try:
            return self.binding_repository._load()
        except (OSError, ValueError):
            if strict:
                raise
            return {}

    def _save_bindings(self, bindings: dict) -> bool:
        return self.binding_repository._save(bindings)

    def _get_bound_tmp_id(self, user_id: str) -> str | None:
        return self.binding_repository.get_tmp_id(str(user_id))

    def _bind_tmp_id(self, user_id: str, tmp_id: str, player_name: str) -> bool:
        return self.binding_repository.bind(str(user_id), tmp_id, player_name)

    def _unbind_tmp_id(self, user_id: str) -> bool:
        return self.binding_repository.unbind(str(user_id))

    @staticmethod
    def _binding_key(event: AstrMessageEvent) -> str:
        sender = str(event.get_sender_id() or "").strip()
        get_platform = getattr(event, "get_platform_name", None)
        platform = get_platform() if callable(get_platform) else ""
        if not platform:
            get_platform = getattr(event, "get_platform_id", None)
            platform = get_platform() if callable(get_platform) else "unknown"
        return f"{platform}:{sender}" if sender else ""

    async def tmpbind(self, event: AstrMessageEvent):
        user_id = self._binding_key(event)
        if not user_id:
            yield event.plain_result("未获取到你的账号 ID，无法绑定")
            return
        match = re.fullmatch(r"绑定\s*([0-9]+)", command_text(event))
        if not match:
            yield MessageEventResult().message("请输入正确的玩家编号，格式：绑定 [TMP ID] 或 绑定 [Steam ID]").use_t2i(False)
            return
        try:
            tmp_id = await self.player_service.resolve_tmp_id(match.group(1))
            player = await self.tmp_api.player_info(int(tmp_id))
        except UnsupportedFeatureError as exc:
            yield event.plain_result(str(exc))
            return
        except PlayerNotFoundError:
            yield event.plain_result("玩家不存在，请检查ID是否正确")
            return
        except (PluginError, ValueError) as exc:
            yield event.plain_result(f"查询失败: {exc}")
            return
        player_name = player.name or "未知"
        if self._bind_tmp_id(user_id, tmp_id, player_name):
            yield event.plain_result(f"绑定成功！\n已将您的账号与TMP玩家 {player_name} (ID: {tmp_id}) 绑定")
        else:
            yield event.plain_result("绑定失败，请稍后重试")

    async def tmpunbind(self, event: AstrMessageEvent):
        user_id = self._binding_key(event)
        if not user_id:
            yield event.plain_result("未获取到你的账号 ID，无法解绑")
            return
        try:
            record = self.binding_repository.record(user_id, strict=True)
        except (OSError, ValueError):
            yield event.plain_result("暂时无法读取绑定数据，解绑未执行")
            return
        if not record:
            yield event.plain_result("您还没有绑定任何TMP账号")
            return
        player_name = record.get("player_name") or "未知玩家" if isinstance(record, dict) else "未知玩家"
        if self._unbind_tmp_id(user_id):
            yield event.plain_result(f"解绑成功！\n已解除与TMP玩家 {player_name}的绑定")
        else:
            yield event.plain_result("解绑失败，请稍后重试")
