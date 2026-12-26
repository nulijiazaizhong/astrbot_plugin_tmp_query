"""TruckersMP VTC queries."""

import re

from ..core.exceptions import PluginError
from ..models.tmp import Vtc, VtcMember, VtcRole
from ..models.vtc import VtcDetails, VtcNews
from .astrbot_compat import ActionRow, AstrMessageEvent, Button, MessageEventResult
from .shared import _format_timestamp_to_beijing, command_text

_HELP = """VTC 车队查询
VTC 列表 [最新/精选/封面精选]
VTC 车队ID（资料）
VTC 全部 车队ID（各类统计）
VTC 新闻 车队ID [新闻ID]
VTC 角色 车队ID [角色ID]
VTC 成员 车队ID [成员ID]
VTC 活动 车队ID [活动ID]（主办）
VTC 参加 车队ID（参加的活动）
VTC 伙伴 车队ID（合作车队）

列表翻页示例：VTC 成员 67596 第2页
成员详情使用列表里的成员 ID，区别于 TMP ID。"""
_GROUPS = {"最新": "recent", "精选": "featured", "封面精选": "featured_cover"}
_SECTIONS = {
    "新闻": "news",
    "角色": "roles",
    "成员": "members",
    "活动": "events",
    "参加": "attending",
    "伙伴": "partners",
}
_DETAIL_KEYS = {
    "新闻": "news_id",
    "角色": "role_id",
    "成员": "member_id",
    "活动": "event_id",
}
_PAGE_SIZE = 10


def _page(title, items, page, command, format_row) -> str:
    if not items:
        return f"{title}\n暂无记录"
    pages = (len(items) + _PAGE_SIZE - 1) // _PAGE_SIZE
    if page > pages:
        raise ValueError(f"{title} 共 {pages} 页，请输入 1 到 {pages} 之间的页码。")
    start = (page - 1) * _PAGE_SIZE
    lines = [f"{title} · 共 {len(items)} 条 · 第 {page}/{pages} 页"]
    lines.extend(format_row(item) for item in items[start : start + _PAGE_SIZE])
    if page < pages:
        lines.append(f"下一页：{command} 第{page + 1}页")
    return "\n".join(lines)


def _role_name(role: VtcRole) -> str:
    return f"{role.name or '未命名角色'}（角色 ID {role.id}）" + (" [车主]" if role.owner else "")


def _member_line(member: VtcMember) -> str:
    owner = " [车主]" if member.is_owner else ""
    role = member.role or next((r.name for r in member.roles if r.name), "")
    return (
        f"{member.name or '未知玩家'}{owner} · 成员 ID {member.member_id or '未知'} · TMP ID {member.tmp_id}"
        + (f" · {role}" if role else "")
    )


def _article_title(article: VtcNews) -> str:
    pinned = "[置顶] " if article.pinned else ""
    return f"{pinned}{article.title or '未命名新闻'}（新闻 ID {article.id}）"


class VtcMixin:
    @staticmethod
    def _vtc_help(event: AstrMessageEvent) -> MessageEventResult:
        platform = getattr(event, "get_platform_name", None)
        if not callable(platform) or platform() not in {"qq_official", "qq_official_webhook"}:
            return MessageEventResult().message(_HELP).use_t2i(False)

        result = MessageEventResult().message(_HELP + "\n“我的车队”系列按钮使用点击者绑定的 TMP 账号。")
        rows = (
            (("list", "车队列表"), ("mine", "我的车队"), ("overview", "我的车队概览")),
            (("recent", "最新车队"), ("featured", "精选车队"), ("cover", "封面精选")),
        )
        for row in rows:
            result.chain.append(
                ActionRow(
                    buttons=[
                        Button(
                            id=f"tmp-bot:vtc_{key}",
                            label=label,
                            action=Button.CallbackAction(data={}),
                            style=Button.Style.PRIMARY,
                        )
                        for key, label in row
                    ],
                    action_timeout=300,
                    fallback_text="可发送 VTC 列表 或 VTC 车队ID 查询。",
                )
            )
        return result.use_t2i(False)

    async def _vtc_button_query(self, event: AstrMessageEvent, *args: str):
        if event.get_button_interaction() is None:
            return
        try:
            query = list(args)
            if query[0] != "列表":
                tmp_id = self._get_bound_tmp_id(self._binding_key(event))
                if not tmp_id:
                    raise ValueError("请先发送「绑定 TMP号」，或直接输入车队 ID 查询，例如 VTC 67596。")
                player = await self.tmp_api.player_info(int(tmp_id))
                if not player.vtc_id or player.vtc_id < 1 or player.is_join_vtc is False:
                    raise ValueError("绑定的玩家尚未加入车队，可发送「VTC 列表」查看车队。")
                query.append(str(player.vtc_id))
            message = await self._vtc_query(query)
        except (PluginError, ValueError) as exc:
            message = str(exc)
        yield MessageEventResult().message(message).use_t2i(False)

    async def tmpvtc_info(self, event: AstrMessageEvent):
        args = command_text(event)[3:].lower().split()
        if not args or args == ["帮助"]:
            yield self._vtc_help(event)
            return
        try:
            message = await self._vtc_query(args)
        except ValueError as exc:
            yield MessageEventResult().message(str(exc)).use_t2i(False)
            return
        except PluginError as exc:
            message = str(exc)
        yield event.plain_result(message)

    async def _vtc_query(self, args: list[str]) -> str:
        page = None
        if match := re.fullmatch(r"第([0-9]{1,9})页", args[-1]):
            page = int(match[1])
            if not page:
                raise ValueError("页码必须为正整数。")
            args = args[:-1]
        if args and args[0] == "列表":
            group = args[1] if len(args) > 1 else None
            if len(args) > 2 or (group and group not in _GROUPS):
                raise ValueError("用法：VTC 列表 [最新/精选/封面精选] [第N页]")
            index = await self.vtc_service.index()
            rows = [
                (label, team)
                for label, field in _GROUPS.items()
                if not group or group == label
                for team in getattr(index, field)
            ]
            return _page(
                "车队列表",
                rows,
                page or 1,
                "VTC " + " ".join(args),
                self._vtc_index_row,
            )

        if len(args) == 1 and args[0].isdecimal():
            args = ["资料", args[0]]
        elif len(args) > 1 and args[0].isdecimal():
            args = [args[1], args[0], *args[2:]]
        if len(args) not in {2, 3}:
            raise ValueError(_HELP)
        section, vtc_id, *item = args
        section = {
            "职位": "角色",
            "主办": "活动",
            "参加活动": "参加",
            "合作伙伴": "伙伴",
        }.get(section, section)
        if section not in _SECTIONS and section not in {"资料", "全部"}:
            raise ValueError(_HELP)
        if not all(re.fullmatch(r"[0-9]{1,19}", value) and 0 < int(value) < 2**63 for value in args[1:]):
            raise ValueError("车队 ID 和详情 ID 必须是正整数。发送 VTC 帮助 查看用法。")
        if item:
            if page or section not in _DETAIL_KEYS:
                raise ValueError(_HELP)
            detail = await self.vtc_service.detail(vtc_id, **{_DETAIL_KEYS[section]: int(item[0])})
            return self._vtc_item(detail)
        if section in {"资料", "全部"}:
            if page:
                raise ValueError(_HELP)
            if section == "资料":
                return self._vtc_profile(await self.vtc_service.detail(vtc_id))
            detail = await self.vtc_service.detail(vtc_id, include="all")
            lines = [f"{detail.name or '未命名车队'}（VTC ID {vtc_id}）"]
            for label, field in _SECTIONS.items():
                lines.append(f"{label} {len(getattr(detail, field))} 条 · VTC {label} {vtc_id}")
            lines.append(f"待处理合作申请 {detail.pending_requests_count or 0} 条")
            return "\n".join(lines)

        command = f"VTC {section} {vtc_id}"
        if section == "成员":
            members = await self.vtc_service.members(vtc_id)
            return _page(command, members, page or 1, command, _member_line)
        field = _SECTIONS[section]
        detail = await self.vtc_service.detail(vtc_id, include=field)
        return self._vtc_list(detail, section, page or 1, command)

    @staticmethod
    def _vtc_list(detail: VtcDetails, section: str, page: int, command: str) -> str:
        title = f"{detail.name or '未命名车队'}（VTC ID {detail.vtc_id}） · {section}"
        if section == "伙伴":
            title += f" · 待处理申请 {detail.pending_requests_count or 0} 条"

        def row(entry):
            if section == "新闻":
                return f"{_article_title(entry)} · {_format_timestamp_to_beijing(entry.published_at)}"
            if section == "角色":
                return _role_name(entry)
            if section == "伙伴":
                team = entry.receiver if entry.sender.vtc_id == detail.vtc_id else entry.sender
                return f"{team.name or '未命名车队'}（VTC ID {team.vtc_id}） · {entry.status or '未知状态'}"
            return f"{entry.name or '未命名活动'}（活动 ID {entry.id}） · {_format_timestamp_to_beijing(entry.start_at)}"

        return _page(title, getattr(detail, _SECTIONS[section]), page, command, row)

    @staticmethod
    def _vtc_index_row(row) -> str:
        label, team = row
        return f"[{label}] {team.name or '未命名车队'}（VTC ID {team.vtc_id}） · {team.member_count or 0} 人"

    def _vtc_item(self, detail: VtcDetails) -> str:
        if detail.event:
            return self._format_event_detail(detail.event)
        lines = [f"{detail.name or '未命名车队'}（VTC ID {detail.vtc_id}）"]
        if article := detail.article:
            lines.append(_article_title(article))
            lines.append(
                f"作者：{article.author or '未知'} · {_format_timestamp_to_beijing(article.published_at)}"
            )
            lines.append(self._clean_tmp_text(article.content or article.content_summary, limit=1500))
        elif role := detail.role:
            lines.append(_role_name(role))
            if role.order is not None:
                lines.append(f"排序：{role.order}")
            if role.color:
                lines.append(f"颜色：{role.color}")
            lines.append(f"创建时间：{_format_timestamp_to_beijing(role.created_at)}")
        elif member := detail.member:
            lines.append(_member_line(member))
            if member.steam_id:
                lines.append(f"Steam ID：{member.steam_id}")
            if member.roles:
                lines.append("角色：" + "、".join(_role_name(r) for r in member.roles))
            elif member.role_id:
                lines.append(f"角色 ID：{member.role_id}")
            lines.append(f"加入时间：{_format_timestamp_to_beijing(member.join_date)}")
            if member.avatar_url:
                lines.append(f"头像：{member.avatar_url}")
        return "\n".join(lines).rstrip()

    def _vtc_profile(self, detail: Vtc) -> str:
        levels = {1: "普通", 2: "橙名", 3: "红名"}
        created = detail.create_time if not (detail.create_time or "").startswith("0001-") else None
        lines = [
            f"车队名称: {detail.name or '未命名车队'}",
            f"VTC ID: {detail.vtc_id}",
            f"认证等级: {levels.get(detail.level, '未知')}",
            f"成员数量: {detail.member_count or 0} 人",
            f"成立时间: {_format_timestamp_to_beijing(created)}",
        ]
        languages = dict.fromkeys(
            self._translate_language(v) for v in [detail.language, *(detail.languages or [])] if v
        )
        games = [key.upper() for key, enabled in (detail.games or {}).items() if enabled]
        recruitment = {"open": "开放招募", "closed": "暂停招募"}
        for label, value in (
            ("车主", detail.owner_username),
            ("车主 TMP ID", detail.owner_tmp_id),
            ("标签", detail.tag),
            ("口号", detail.slogan),
            (
                "招募状态",
                recruitment.get((detail.recruitment or "").lower(), detail.recruitment),
            ),
            ("语言", "、".join(languages)),
            ("游戏", "、".join(games)),
            ("DLC", "、".join((detail.dlcs or {}).values())),
            ("简介", self._clean_tmp_text(detail.information, limit=350)),
            ("规则", self._clean_tmp_text(detail.rules, limit=350)),
            ("入队要求", self._clean_tmp_text(detail.requirements, limit=350)),
            ("网站", detail.website),
            *(detail.socials or {}).items(),
            ("队徽", detail.logo_url),
            ("封面", detail.cover_url),
        ):
            if value:
                lines.append(f"{label}: {value}")
        return "\n".join(lines)
