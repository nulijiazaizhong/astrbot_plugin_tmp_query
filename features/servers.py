"""TruckersMP server status for ETS2 and ATS."""

import re

from ..core.exceptions import PluginError
from ..models.tmp import Server
from .astrbot_compat import ActionRow, AstrMessageEvent, Button, Image, MessageEventResult, Plain
from .shared import command_text, supports_button_callbacks


class ServersMixin:
    _SERVER_GAME_ALIASES = {
        "ets": "ETS2",
        "ets2": "ETS2",
        "e": "ETS2",
        "欧卡": "ETS2",
        "欧洲": "ETS2",
        "ats": "ATS",
        "a": "ATS",
        "美卡": "ATS",
        "美国": "ATS",
    }

    @staticmethod
    def _markdown_cell(value: str) -> str:
        return str(value).replace("|", "\\|").replace("\n", " ")

    def _resolve_server_game(self, game_filter: str | None, event: AstrMessageEvent) -> str | None:
        token = game_filter
        if token is None:
            match = re.search(r"服务器\s+(\S+)", command_text(event), flags=re.IGNORECASE)
            token = match.group(1) if match else None
        if token is None:
            if not game_filter and command_text(event).strip().lower() == "服务器":
                return None
            return "ETS2"
        return self._SERVER_GAME_ALIASES.get(str(token).strip().lower())

    def _format_server_status(self, game: str, servers: list[Server]) -> str:
        game_label = "美卡" if game == "ATS" else "欧卡"
        heading = f"{game_label}服务器状态"
        if not servers:
            return f"{heading}\n\n暂无{game_label}服务器数据"
        lines = [
            heading,
            "",
            "| 服务器 | 状态 | 人数 | 队列 | 特性 |",
            "| --- | --- | ---: | ---: | --- |",
        ]
        for server in servers:
            name = self._markdown_cell(server.server_name or server.short_name or "未知服务器")
            status = "🟢 在线" if server.is_online else "⚫ 离线"
            characters = []
            if not server.afk_enable:
                characters.append("⏱挂机")
            if server.collisions_enable:
                characters.append("💥碰撞")
            if getattr(server, "police_car_enable", False):
                characters.append("👮警车")
            if getattr(server, "speed_limiter_enable", False):
                characters.append("🏁限速")
            lines.append(
                f"| {name} | {status} | {server.player_count or 0}/{server.max_player or 0} "
                f"| {server.queue_count or 0} | {' '.join(characters) or '-'} |"
            )
        return "\n".join(lines)

    async def _server_query(
        self, event: AstrMessageEvent, game: str, force_text: bool = False, force_image: bool = False
    ):
        try:
            servers = await self.server_service.list_for_game(game)
        except PluginError as exc:
            yield event.plain_result(str(exc))
            return
        text = self._format_server_status(game, servers)
        get_platform = getattr(event, "get_platform_name", None)
        platform = get_platform() if callable(get_platform) else ""
        is_onebot = platform == "aiocqhttp"
        if is_onebot or (force_image and not force_text):
            image = await self._render_text_to_image(text)
            if isinstance(image, (bytes, bytearray)):
                yield event.chain_result([Image.fromBytes(image)])
                return
            if isinstance(image, str) and image.startswith("http"):
                yield event.chain_result([Image.fromURL(image)])
                return
        if force_text or is_onebot or platform in {"qq_official", "qq_official_webhook"}:
            yield MessageEventResult().message(text).use_t2i(False)
        else:
            yield event.plain_result(text)

    async def tmpserver(self, event: AstrMessageEvent, game_filter: str | None = None, force_text: bool = False):
        game = self._resolve_server_game(game_filter, event)
        if game is None:
            help_text = (
                "服务器查询帮助\n"
                "服务器 帮助：显示查询按钮\n"
                "服务器 ETS2：查询欧卡服务器\n"
                "服务器 ATS：查询美卡服务器\n"
                "服务器 路况 [e/a] [服务器]：查询热门地点路况\n"
                "游戏：e=ETS2（欧卡），a=ATS（美卡）；例如 路况 e s1\n"
                "服务器 时间：查询游戏内时间"
            )
            if not supports_button_callbacks(event):
                yield MessageEventResult().message(help_text).use_t2i(False)
                return

            def make_button(button_id: str, label: str) -> Button:
                return Button(
                    id=button_id,
                    label=label,
                    action=Button.CallbackAction(data={}),
                    style=Button.Style.PRIMARY,
                )

            buttons = [
                ActionRow(
                    buttons=[
                        make_button("tmp-bot:server_ets2", "服务器 ETS2"),
                        make_button("tmp-bot:server_ats", "服务器 ATS"),
                        make_button("tmp-bot:server_time", "游戏时间"),
                    ],
                    action_timeout=300,
                    fallback_text="当前平台不支持按钮，请发送 服务器 ETS2、服务器 ATS 或 服务器 时间。",
                ),
                ActionRow(
                    buttons=[
                        make_button("tmp-bot:server_traffic", "路况 e s1"),
                        make_button("tmp-bot:server_traffic_e_s2", "路况 e s2"),
                        make_button("tmp-bot:server_traffic_e_p", "路况 e p"),
                        make_button("tmp-bot:server_traffic_e_a", "路况 e a"),
                    ],
                    action_timeout=300,
                    fallback_text="欧卡路况：路况 e s1、路况 e s2、路况 e p、路况 e a。",
                ),
                ActionRow(
                    buttons=[
                        make_button("tmp-bot:server_traffic_a_s1", "路况 a s1"),
                        make_button("tmp-bot:server_traffic_a_s2", "路况 a s2"),
                        make_button("tmp-bot:server_traffic_a_a", "路况 a a"),
                    ],
                    action_timeout=300,
                    fallback_text="美卡路况：路况 a s1、路况 a s2、路况 a a。",
                ),
            ]
            result = MessageEventResult()
            result.chain = [Plain(help_text), *buttons]
            yield result.use_t2i(False)
            return
        explicit_command = game_filter is not None or bool(
            re.search(r"^服务器\s+\S+$", command_text(event), flags=re.IGNORECASE)
        )
        async for result in self._server_query(event, game, force_text=force_text, force_image=explicit_command):
            yield result
