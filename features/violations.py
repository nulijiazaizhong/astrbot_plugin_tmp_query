"""TruckersMP player bans and violation output."""

from ..core.exceptions import PluginError
from .astrbot_compat import AstrMessageEvent, MessageEventResult


class ViolationsMixin:
    async def tmpviolations(self, event: AstrMessageEvent):
        tmp_id, error = await self._resolve_tmp_id_for_user_command(event, "查违规")
        if error:
            yield MessageEventResult().message(error).use_t2i(False)
            return
        try:
            await self.violation_service.history(tmp_id)
        except PluginError as exc:
            yield event.plain_result(str(exc))
