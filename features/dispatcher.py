"""Message routing and the command menu."""

import re

from .astrbot_compat import ActionRow, AstrMessageEvent, Button, Image, MessageEventResult, Plain
from .shared import command_text


class DispatcherMixin:
    _EXACT_COMMANDS = {
        "解绑": "tmpunbind",
        "dlc 帮助": "tmpdlc_help",
        "dlc 全部": "tmpdlc_category",
        "dlc 列表": "tmpdlc_category",
        "dlc 地图": "tmpdlc_category",
        "dlc 玩法": "tmpdlc_category",
        "dlc 货物": "tmpdlc_category",
        "dlc 挂车": "tmpdlc_category",
        "dlc 改装/内饰": "tmpdlc_category",
        "dlc 涂装": "tmpdlc_category",
        "dlc 免费": "tmpdlc_category",
        "总里程排行": "tmprank_total",
        "今日里程排行": "tmprank_today",
        "服务器 帮助": "tmpserver",
        "服务器 时间": "tmpserver_time",
        "插件版本": "tmpversion",
        "资讯": "tmpnews_help",
        "资讯 scs": "tmpnews",
        "资讯 tmp": "tmpnews",
        "资讯 truckersmp": "tmpnews",
        "tmp菜单": "tmphelp",
    }
    _ARGUMENT_COMMANDS = (
        (re.compile(r"绑定\s*[0-9]*"), "tmpbind"),
        (re.compile(r"(?:查询|查)(?:\s*\d+)?"), "tmpquery"),
        (re.compile(r"定位(?:\s*\d+)?"), "tmplocate"),
        (re.compile(r"足迹(?:\s*\S+)?(?:\s*\d+)?"), "tmptoday_footprint"),
        (re.compile(r"查封禁(?:\s*\d+)?"), "tmpbans"),
        (re.compile(r"资讯(?:\s+(?:scs|scs software|truckersmp|tmp|全部|all))?"), "tmpnews"),
        (re.compile(r"活动\s*\d+"), "tmpevent_detail"),
        (re.compile(r"vtc(?:帮助|\s+.*|\d+.*)?"), "tmpvtc_info"),
        (re.compile(r"(?:服务器\s+)?路况(?:\s+\S+){0,2}"), "tmptraffic"),
        (re.compile(r"服务器\s+(?:ets2|ats|欧卡|美卡)"), "tmpserver"),
    )
    _MENTION_COMMANDS = {
        "查询": "tmpquery",
        "查": "tmpquery",
        "定位": "tmplocate",
        "足迹": "tmptoday_footprint",
        "查封禁": "tmpbans",
    }

    def _match_command(self, msg: str, event: AstrMessageEvent) -> str | None:
        if name := self._EXACT_COMMANDS.get(msg):
            return name
        for pattern, name in self._ARGUMENT_COMMANDS:
            if pattern.fullmatch(msg):
                return name
        mention_prefix = re.match(
            rf"^({'|'.join(map(re.escape, self._MENTION_COMMANDS))})(?=$|\s|<@|<qqbot-at-user|\[cq:at)",
            msg,
        )
        if mention_prefix and self._mentioned_user_id(event):
            return self._MENTION_COMMANDS[mention_prefix.group(1)]
        return None

    async def _run_command_once(self, event: AstrMessageEvent, results):
        """Run a command handler once when both AstrBot and the raw event hook see it."""
        if getattr(event, "_tmp_bot_command_handled", False):
            return
        event._tmp_bot_command_handled = True
        async for result in results:
            yield result

    async def _dispatch_message(self, event: AstrMessageEvent):
        if getattr(event, "_tmp_bot_command_handled", False):
            return
        msg = command_text(event).lower()
        if not msg:
            return

        handler = self._match_command(msg, event)
        if msg.startswith(("查询", "查")):
            self.log.debug(f"查询命令路由: msg={msg!r} mentioned={self._mentioned_user_id(event)} handler={handler}")
        show_usage = msg == "活动"
        if not handler and not show_usage:
            return

        # The general event listener and AstrBot's command handler can both receive it.
        event._tmp_bot_command_handled = True
        if show_usage:
            yield MessageEventResult().message("用法: 活动 [活动ID]").use_t2i(False)
        elif handler == "tmpserver":
            async for result in self.tmpserver(event):
                yield result
        else:
            async for result in getattr(self, handler)(event):
                yield result

    async def tmphelp(self, event: AstrMessageEvent):
        """[命令: TMP菜单] 显示本插件的命令使用说明。"""
        main_help = """TMP查询姬指令菜单 v2

独立命令:
1. 绑定 [TMP ID]
2. 解绑
3. 查询/查 [TMP ID]
4. 定位 [TMP ID]
5. 总里程排行
6. 今日里程排行
7. 足迹 [服务器简称] [TMP ID]
8. 查封禁 [TMP ID]
9. 活动 [活动ID]
10. VTC [车队ID] / VTC 列表 / VTC 帮助
    VTC 新闻/角色/成员/活动/参加/伙伴/全部 [车队ID]
11. 插件版本
12. 资讯 SCS / 资讯 TMP
13. TMP菜单

服务器指令组:
- 服务器 帮助（显示 ETS2/ATS、全部路况、游戏时间按钮）
- 服务器 ETS2 / 服务器 ATS
- 服务器 路况 [e/a] [服务器简称]（e=ETS2，a=ATS）
- 服务器 时间

路况示例: 路况 e s1（欧卡），路况 a s1（美卡）

DLC 指令组:
- DLC 帮助（显示分类按钮）
- DLC 全部 / DLC 列表
- DLC 地图 / DLC 玩法 / DLC 货物 / DLC 挂车
- DLC 改装/内饰 / DLC 涂装 / DLC 免费

使用提示: 绑定后可直接发送 查询/定位/足迹/查封禁；地图 source 支持 Europe、TMP、Europe_Promods、TMP_Promods。
"""
        get_platform = getattr(event, "get_platform_name", None)
        platform = get_platform() if callable(get_platform) else ""
        if platform not in {"qq_official", "qq_official_webhook"}:
            image = await self._render_text_to_image(main_help)
            if isinstance(image, (bytes, bytearray)):
                yield event.chain_result([Image.fromBytes(image)])
                return
            if isinstance(image, str) and image.startswith("http"):
                yield event.chain_result([Image.fromURL(image)])
                return
            yield MessageEventResult().message(main_help).use_t2i(False)
            return

        rows = [
            [
                ("tmp-bot:server_ets2", "服务器 ETS2"),
                ("tmp-bot:server_ats", "服务器 ATS"),
                ("tmp-bot:server_time", "服务器 时间"),
            ],
            [
                ("tmp-bot:server_traffic", "路况 e s1"),
                ("tmp-bot:rank_total", "总里程排行"),
                ("tmp-bot:rank_today", "今日里程排行"),
            ],
            [
                ("tmp-bot:dlc_all", "DLC 全部"),
                ("tmp-bot:dlc_map", "DLC 地图"),
                ("tmp-bot:dlc_type_0", "DLC 玩法"),
            ],
            [("tmp-bot:dlc_type_6", "DLC 免费"), ("tmp-bot:version", "插件版本")],
            [("tmp-bot:news_scs", "SCS 资讯"), ("tmp-bot:news_tmp", "TMP 资讯")],
        ]
        buttons = [
            ActionRow(
                buttons=[
                    Button(
                        id=button_id,
                        label=label,
                        action=Button.CallbackAction(data={}),
                        style=Button.Style.PRIMARY,
                    )
                    for button_id, label in row
                ],
                action_timeout=300,
                fallback_text="当前平台不支持按钮，请直接发送命令：" + "、".join(label for _, label in row) + "。",
            )
            for row in rows
        ]
        result = MessageEventResult()
        result.chain = [Plain(main_help), *buttons]
        yield result.use_t2i(False)
