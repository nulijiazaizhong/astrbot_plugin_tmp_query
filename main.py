"""AstrBot plugin entry point and command registration."""

from .features.astrbot_compat import AstrMessageEvent, Star, filter, register
from .features.avatars import AvatarMixin
from .features.bindings import BindingMixin
from .features.dispatcher import DispatcherMixin
from .features.dlc import DlcMixin
from .features.events import EventsMixin
from .features.footprint import FootprintMixin
from .features.lifecycle import LifecycleMixin
from .features.location import LocationMixin
from .features.maps import MapMixin
from .features.news import NewsMixin
from .features.player import PlayerMixin
from .features.ranking import RankingMixin
from .features.rendering import RenderingMixin
from .features.servers import ServersMixin
from .features.shared import command_text
from .features.traffic import TrafficMixin
from .features.translation import TranslationMixin
from .features.updates import UpdateMixin
from .features.violations import ViolationsMixin
from .features.vtc import VtcMixin


@register("tmp-bot", "BGYdook", "欧卡2TMP查询插件", "2.0.12", "https://github.com/nulijiazaizhong/astrbot_plugin_tmp_query")
class TmpBotPlugin(
    LifecycleMixin,
    AvatarMixin,
    BindingMixin,
    DispatcherMixin,
    DlcMixin,
    EventsMixin,
    FootprintMixin,
    LocationMixin,
    MapMixin,
    PlayerMixin,
    RankingMixin,
    RenderingMixin,
    ServersMixin,
    TrafficMixin,
    TranslationMixin,
    NewsMixin,
    UpdateMixin,
    ViolationsMixin,
    VtcMixin,
    Star,
):
    """TruckersMP commands for AstrBot."""

    @filter.on_platform_loaded()
    async def _on_platform_loaded_restore_sessions(self):
        """平台实例加载或重载后恢复已确认的 QQ 会话路由。"""
        self._restore_qq_official_sessions()

    @filter.event_message_type(filter.EventMessageType.ALL)
    async def _on_any_message_dispatch(self, event: AstrMessageEvent):
        """接收全部消息，记录通知群会话并分发无前缀命令。"""
        self._remember_tmp_update_group(event)
        async for result in self._dispatch_message(event):
            yield result

    @filter.command("绑定")
    async def cmd_tmp_bind(self, event: AstrMessageEvent, tmp_id: str | None = None):
        """绑定 TMP ID；留空时显示用法。"""
        async for result in self._run_command_once(event, self.tmpbind(event)):
            yield result

    @filter.command("解绑")
    async def cmd_tmp_unbind(self, event: AstrMessageEvent):
        """解除当前平台账号与 TMP ID 的绑定。"""
        async for result in self._run_command_once(event, self.tmpunbind(event)):
            yield result

    @filter.command("查询", alias={"查"})
    async def cmd_tmp_query(self, event: AstrMessageEvent, tmp_id: str | None = None):
        """查询玩家资料；可指定 TMP ID、Steam ID、@用户或使用绑定 ID。"""
        async for result in self._run_command_once(event, self.tmpquery(event)):
            yield result

    @filter.command("定位")
    async def cmd_tmp_locate(self, event: AstrMessageEvent, tmp_id: str | None = None):
        """查询玩家实时位置并绘制地图；可指定 TMP ID、@用户或使用绑定 ID。"""
        async for result in self._run_command_once(event, self.tmplocate(event)):
            yield result

    @filter.command("总里程排行")
    async def cmd_tmp_rank_total(self, event: AstrMessageEvent):
        """查看玩家总里程排行榜及绑定用户的个人名次。"""
        async for result in self._run_command_once(event, self.tmprank_total(event)):
            yield result

    @filter.command("今日里程排行")
    async def cmd_tmp_rank_today(self, event: AstrMessageEvent):
        """查看玩家今日里程排行榜及绑定用户的个人名次。"""
        async for result in self._run_command_once(event, self.tmprank_today(event)):
            yield result

    @filter.command("足迹")
    async def cmd_tmp_today_footprint(
        self, event: AstrMessageEvent, server: str | None = None, tmp_id: str | None = None
    ):
        """查询北京时间当天足迹；支持服务器简称、多服务器合并和绑定 ID。"""
        async for result in self._run_command_once(event, self.tmptoday_footprint(event)):
            yield result

    @filter.command("查封禁")
    async def cmd_tmp_bans(self, event: AstrMessageEvent, tmp_id: str | None = None):
        """查询玩家当前封禁状态及公开封禁记录。"""
        async for result in self._run_command_once(event, self.tmpbans(event)):
            yield result

    @filter.button_action("tmp-bot:rank_total")
    async def cb_tmp_rank_total(self, event: AstrMessageEvent):
        """处理总里程排行按钮点击，以文本返回排行榜。"""
        if event.get_button_interaction() is None:
            return
        async for result in self.tmprank_total(event):
            yield result

    @filter.button_action("tmp-bot:rank_today")
    async def cb_tmp_rank_today(self, event: AstrMessageEvent):
        """处理今日里程排行按钮点击，以文本返回排行榜。"""
        if event.get_button_interaction() is None:
            return
        async for result in self.tmprank_today(event):
            yield result

    @filter.button_action("tmp-bot:version")
    async def cb_tmp_version(self, event: AstrMessageEvent):
        """处理插件版本按钮点击并返回版本信息。"""
        if event.get_button_interaction() is None:
            return
        async for result in self.tmpversion(event):
            yield result

    @filter.command("活动")
    async def cmd_tmp_event_detail(self, event: AstrMessageEvent, event_id: str | None = None):
        """按活动 ID 查询 TruckersMP 活动详情。"""
        async for result in self._run_command_once(event, self.tmpevent_detail(event)):
            yield result

    @filter.command("VTC", alias={"vtc", "VTC帮助", "vtc帮助"})
    async def cmd_tmp_vtc_info(
        self, event: AstrMessageEvent, vtc_id: str | None = None, section: str | None = None, item: str | None = None
    ):
        """查询车队资料、列表、新闻、角色、成员、活动和伙伴，使用 VTC 帮助 查看用法。"""
        async for result in self._run_command_once(event, self.tmpvtc_info(event)):
            yield result

    @filter.button_action("tmp-bot:vtc_list")
    async def cb_tmp_vtc_list(self, event: AstrMessageEvent):
        async for result in self._vtc_button_query(event, "列表"):
            yield result

    @filter.button_action("tmp-bot:vtc_recent")
    async def cb_tmp_vtc_recent(self, event: AstrMessageEvent):
        async for result in self._vtc_button_query(event, "列表", "最新"):
            yield result

    @filter.button_action("tmp-bot:vtc_featured")
    async def cb_tmp_vtc_featured(self, event: AstrMessageEvent):
        async for result in self._vtc_button_query(event, "列表", "精选"):
            yield result

    @filter.button_action("tmp-bot:vtc_cover")
    async def cb_tmp_vtc_cover(self, event: AstrMessageEvent):
        async for result in self._vtc_button_query(event, "列表", "封面精选"):
            yield result

    @filter.button_action("tmp-bot:vtc_mine")
    async def cb_tmp_vtc_mine(self, event: AstrMessageEvent):
        async for result in self._vtc_button_query(event, "资料"):
            yield result

    @filter.button_action("tmp-bot:vtc_overview")
    async def cb_tmp_vtc_overview(self, event: AstrMessageEvent):
        async for result in self._vtc_button_query(event, "全部"):
            yield result

    @filter.command("插件版本")
    async def cmd_tmp_plugin_version(self, event: AstrMessageEvent):
        """查询 TMP 联机插件版本及其支持的游戏版本。"""
        async for result in self._run_command_once(event, self.tmpversion(event)):
            yield result

    @filter.command("资讯")
    async def cmd_tmp_news_root(self, event: AstrMessageEvent):
        """显示 SCS 与 TMP 资讯查询按钮。"""
        if command_text(event).lower() != "资讯":
            return
        async for result in self._run_command_once(event, self.tmpnews_help(event)):
            yield result
        event.stop_event()

    @filter.command("资讯 SCS")
    async def cmd_tmp_news_scs(self, event: AstrMessageEvent):
        """查询 SCS Software 最新资讯及分享海报。"""
        async for result in self._run_command_once(event, self.tmpnews(event, "scs")):
            yield result

    @filter.command("资讯 TMP", alias={"资讯 TruckersMP"})
    async def cmd_tmp_news_tmp(self, event: AstrMessageEvent):
        """查询 TruckersMP 最新资讯及分享海报。"""
        async for result in self._run_command_once(event, self.tmpnews(event, "truckersmp")):
            yield result

    @filter.button_action("tmp-bot:news_scs")
    async def cb_tmp_news_scs(self, event: AstrMessageEvent):
        """处理 SCS 资讯按钮并仅返回文章链接。"""
        if event.get_button_interaction() is None:
            return
        async for result in self.tmpnews(event, "scs", force_text=True):
            yield result

    @filter.button_action("tmp-bot:news_tmp")
    async def cb_tmp_news_tmp(self, event: AstrMessageEvent):
        """处理 TMP 资讯按钮并仅返回文章链接。"""
        if event.get_button_interaction() is None:
            return
        async for result in self.tmpnews(event, "truckersmp", force_text=True):
            yield result

    @filter.command("TMP菜单")
    async def cmd_tmp_help(self, event: AstrMessageEvent):
        """显示本插件的命令使用说明。"""
        async for result in self._run_command_once(event, self.tmphelp(event)):
            yield result

    @filter.command("服务器")
    async def cmd_server_root(self, event: AstrMessageEvent):
        """显示服务器指令组帮助及查询按钮。"""
        if command_text(event).lower() != "服务器":
            return
        async for result in self._run_command_once(event, self.tmpserver(event)):
            yield result
        event.stop_event()

    @filter.command("服务器 帮助")
    async def cmd_server_help(self, event: AstrMessageEvent):
        """显示服务器查询帮助及状态、路况和时间快捷按钮。"""
        async for result in self._run_command_once(event, self.tmpserver(event)):
            yield result

    @filter.command("服务器 ETS2", alias={"服务器 欧卡"})
    async def cmd_server_ets2(self, event: AstrMessageEvent):
        """查询 ETS2 服务器状态、人数、队列和服务器特性。"""
        async for result in self._run_command_once(event, self.tmpserver(event, game_filter="ets2")):
            yield result

    @filter.command("服务器 ATS", alias={"服务器 美卡"})
    async def cmd_server_ats(self, event: AstrMessageEvent):
        """查询 ATS 服务器状态、人数、队列和服务器特性。"""
        async for result in self._run_command_once(event, self.tmpserver(event, game_filter="ats")):
            yield result

    @filter.command("服务器 路况")
    async def cmd_server_traffic(
        self, event: AstrMessageEvent, game: str | None = None, server: str | None = None
    ):
        """查询 ETS2/ATS 服务器热门路况；e 表示 ETS2，a 表示 ATS。"""
        async for result in self._run_command_once(event, self.tmptraffic(event)):
            yield result

    @filter.command("服务器 时间")
    async def cmd_server_time(self, event: AstrMessageEvent):
        """查询 TruckersMP 当前游戏内时间。"""
        async for result in self._run_command_once(event, self.tmpserver_time(event)):
            yield result

    @filter.button_action("tmp-bot:server_ets2")
    async def cb_tmp_server_ets2(self, event: AstrMessageEvent):
        """处理 ETS2 按钮点击，以文本返回欧卡服务器状态。"""
        if event.get_button_interaction() is None:
            return
        async for result in self._server_query(event, "ETS2", force_text=True):
            yield result

    @filter.button_action("tmp-bot:server_ats")
    async def cb_tmp_server_ats(self, event: AstrMessageEvent):
        """处理 ATS 按钮点击，以文本返回美卡服务器状态。"""
        if event.get_button_interaction() is None:
            return
        async for result in self._server_query(event, "ATS", force_text=True):
            yield result

    @filter.button_action("tmp-bot:server_traffic")
    async def cb_tmp_server_traffic(self, event: AstrMessageEvent):
        """处理路况 e s1 按钮点击并以文本返回欧卡路况查询结果。"""
        if event.get_button_interaction() is None:
            return
        async for result in self._traffic_query(event, "e", "s1", force_text=True):
            yield result

    @filter.button_action("tmp-bot:server_traffic_e_s2")
    async def cb_tmp_server_traffic_e_s2(self, event: AstrMessageEvent):
        """处理路况 e s2 按钮点击并以文本返回欧卡路况查询结果。"""
        if event.get_button_interaction() is None:
            return
        async for result in self._traffic_query(event, "e", "s2", force_text=True):
            yield result

    @filter.button_action("tmp-bot:server_traffic_e_p")
    async def cb_tmp_server_traffic_e_p(self, event: AstrMessageEvent):
        """处理路况 e p 按钮点击并以文本返回欧卡 ProMods 路况查询结果。"""
        if event.get_button_interaction() is None:
            return
        async for result in self._traffic_query(event, "e", "p", force_text=True):
            yield result

    @filter.button_action("tmp-bot:server_traffic_e_a")
    async def cb_tmp_server_traffic_e_a(self, event: AstrMessageEvent):
        """处理路况 e a 按钮点击并以文本返回欧卡 Arcade 路况查询结果。"""
        if event.get_button_interaction() is None:
            return
        async for result in self._traffic_query(event, "e", "a", force_text=True):
            yield result

    @filter.button_action("tmp-bot:server_traffic_a_s1")
    async def cb_tmp_server_traffic_a_s1(self, event: AstrMessageEvent):
        """处理路况 a s1 按钮点击并以文本返回美卡 EU Simulation 路况查询结果。"""
        if event.get_button_interaction() is None:
            return
        async for result in self._traffic_query(event, "a", "s1", force_text=True):
            yield result

    @filter.button_action("tmp-bot:server_traffic_a_s2")
    async def cb_tmp_server_traffic_a_s2(self, event: AstrMessageEvent):
        """处理路况 a s2 按钮点击并以文本返回美卡 US Simulation 路况查询结果。"""
        if event.get_button_interaction() is None:
            return
        async for result in self._traffic_query(event, "a", "s2", force_text=True):
            yield result

    @filter.button_action("tmp-bot:server_traffic_a_a")
    async def cb_tmp_server_traffic_a_a(self, event: AstrMessageEvent):
        """处理路况 a a 按钮点击并以文本返回美卡 US Arcade 路况查询结果。"""
        if event.get_button_interaction() is None:
            return
        async for result in self._traffic_query(event, "a", "a", force_text=True):
            yield result

    @filter.button_action("tmp-bot:server_time")
    async def cb_tmp_server_time(self, event: AstrMessageEvent):
        """处理游戏时间按钮点击并返回当前服务器时间。"""
        if event.get_button_interaction() is None:
            return
        async for result in self.tmpserver_time(event):
            yield result

    @filter.command("DLC")
    async def cmd_dlc_root(self, event: AstrMessageEvent):
        """显示 DLC 指令组帮助及分类查询按钮。"""
        if command_text(event).lower() != "dlc":
            return
        async for result in self._run_command_once(event, self.tmpdlc_help(event)):
            yield result
        event.stop_event()

    @filter.command("DLC 帮助")
    async def cmd_dlc_help(self, event: AstrMessageEvent):
        """显示 DLC 查询帮助及分类快捷按钮。"""
        async for result in self._run_command_once(event, self.tmpdlc_help(event)):
            yield result

    @filter.command("DLC 全部", alias={"DLC 列表"})
    async def cmd_dlc_all(self, event: AstrMessageEvent):
        """查询全部 DLC；列表为等价别名。"""
        async for result in self._run_command_once(event, self.tmpdlc_list(event)):
            yield result

    @filter.command("DLC 地图")
    async def cmd_dlc_map(self, event: AstrMessageEvent):
        """查询地图 DLC（type=1）。"""
        async for result in self._run_command_once(event, self.tmpdlc_category(event)):
            yield result

    @filter.command("DLC 玩法")
    async def cmd_dlc_gameplay(self, event: AstrMessageEvent):
        """查询玩法 DLC（type=0）。"""
        async for result in self._run_command_once(event, self.tmpdlc_category(event)):
            yield result

    @filter.command("DLC 货物")
    async def cmd_dlc_cargo(self, event: AstrMessageEvent):
        """查询货物 DLC（type=2）。"""
        async for result in self._run_command_once(event, self.tmpdlc_category(event)):
            yield result

    @filter.command("DLC 挂车")
    async def cmd_dlc_trailer(self, event: AstrMessageEvent):
        """查询挂车 DLC（type=3）。"""
        async for result in self._run_command_once(event, self.tmpdlc_category(event)):
            yield result

    @filter.command("DLC 改装/内饰")
    async def cmd_dlc_tuning(self, event: AstrMessageEvent):
        """查询改装和内饰 DLC（type=4）。"""
        async for result in self._run_command_once(event, self.tmpdlc_category(event)):
            yield result

    @filter.command("DLC 涂装")
    async def cmd_dlc_paint(self, event: AstrMessageEvent):
        """查询涂装 DLC（type=5）。"""
        async for result in self._run_command_once(event, self.tmpdlc_category(event)):
            yield result

    @filter.command("DLC 免费")
    async def cmd_dlc_free(self, event: AstrMessageEvent):
        """查询免费 DLC（type=6）。"""
        async for result in self._run_command_once(event, self.tmpdlc_category(event)):
            yield result

    @filter.button_action("tmp-bot:dlc_all")
    async def cb_tmp_dlc_all(self, event: AstrMessageEvent):
        """处理全部 DLC 按钮点击，以文本返回 DLC 列表。"""
        if event.get_button_interaction() is None:
            return
        async for result in self._show_dlc(event, None, force_text=True):
            yield result

    @filter.button_action("tmp-bot:dlc_map")
    async def cb_tmp_dlc_map(self, event: AstrMessageEvent):
        """处理地图 DLC 按钮点击，以文本返回地图 DLC 列表。"""
        if event.get_button_interaction() is None:
            return
        async for result in self._show_dlc(event, 1, force_text=True):
            yield result

    @filter.button_action("tmp-bot:dlc_type_0")
    async def cb_tmp_dlc_gameplay(self, event: AstrMessageEvent):
        """处理玩法 DLC 按钮点击，以文本返回玩法 DLC 列表。"""
        async for result in self._dlc_button_query(event, 0):
            yield result

    @filter.button_action("tmp-bot:dlc_type_2")
    async def cb_tmp_dlc_cargo(self, event: AstrMessageEvent):
        """处理货物 DLC 按钮点击，以文本返回货物 DLC 列表。"""
        async for result in self._dlc_button_query(event, 2):
            yield result

    @filter.button_action("tmp-bot:dlc_type_3")
    async def cb_tmp_dlc_trailer(self, event: AstrMessageEvent):
        """处理挂车 DLC 按钮点击，以文本返回挂车 DLC 列表。"""
        async for result in self._dlc_button_query(event, 3):
            yield result

    @filter.button_action("tmp-bot:dlc_type_4")
    async def cb_tmp_dlc_tuning(self, event: AstrMessageEvent):
        """处理改装和内饰 DLC 按钮点击，以文本返回对应列表。"""
        async for result in self._dlc_button_query(event, 4):
            yield result

    @filter.button_action("tmp-bot:dlc_type_5")
    async def cb_tmp_dlc_paint(self, event: AstrMessageEvent):
        """处理涂装 DLC 按钮点击，以文本返回涂装 DLC 列表。"""
        async for result in self._dlc_button_query(event, 5):
            yield result

    @filter.button_action("tmp-bot:dlc_type_6")
    async def cb_tmp_dlc_free(self, event: AstrMessageEvent):
        """处理免费 DLC 按钮点击，以文本返回免费 DLC 列表。"""
        async for result in self._dlc_button_query(event, 6):
            yield result

    async def _dlc_button_query(self, event: AstrMessageEvent, dlc_type: int):
        if event.get_button_interaction() is None:
            return
        async for result in self._show_dlc(event, dlc_type, force_text=True):
            yield result
