"""Map DLC lookup and image output."""

import asyncio
import base64
import re

import aiohttp

from ..core.exceptions import PluginError
from .astrbot_compat import ActionRow, AstrMessageEvent, Button, Image, MessageEventResult, Plain, logger
from .shared import command_text, read_response_bytes, supports_button_callbacks


class DlcMixin:
    DLC_TYPE_NAMES = {0: "玩法", 1: "地图", 2: "货物", 3: "挂车", 4: "改装/内饰", 5: "涂装", 6: "免费"}
    DLC_TEXT_COMMAND_TYPES = {
        "dlc 全部": None,
        "dlc 列表": None,
        "dlc 地图": 1,
        "dlc 玩法": 0,
        "dlc 货物": 2,
        "dlc 挂车": 3,
        "dlc 改装/内饰": 4,
        "dlc 涂装": 5,
        "dlc 免费": 6,
    }
    DLC_IMAGE_HOSTS = frozenset(
        {
            "cdn.steamstatic.com",
            "cdn.cloudflare.steamstatic.com",
            "cdn.akamai.steamstatic.com",
            "cdn.fastly.steamstatic.com",
            "shared.cloudflare.steamstatic.com",
            "shared.akamai.steamstatic.com",
            "shared.fastly.steamstatic.com",
            "store.cloudflare.steamstatic.com",
            "store.akamai.steamstatic.com",
            "store.fastly.steamstatic.com",
            "steamcdn-a.akamaihd.net",
            "shared.steamstatic.com",
        }
    )

    @classmethod
    def _is_dlc_header_url(cls, url: str) -> bool:
        from urllib.parse import urlsplit

        try:
            parsed = urlsplit(url)
            if (
                parsed.scheme != "https"
                or parsed.hostname not in cls.DLC_IMAGE_HOSTS
                or parsed.username is not None
                or parsed.port not in (None, 443)
                or parsed.fragment
            ):
                return False
        except ValueError:
            return False
        return bool(
            re.fullmatch(
                r"/(?:store_item_assets/)?steam/apps/[0-9]+/(?:[a-z0-9_-]+/)*[a-z0-9_.-]+\.(?:jpe?g|png|webp)",
                parsed.path,
                re.IGNORECASE,
            )
        )

    async def _embed_dlc_headers(self, urls: list[str]) -> dict[str, str]:
        if not self.session:
            return {}
        candidates = dict.fromkeys(url for url in urls if self._is_dlc_header_url(url))
        images = {}
        semaphore = asyncio.Semaphore(8)
        loop = asyncio.get_running_loop()
        deadline = loop.time() + 6
        remaining_bytes = 4 * 1024 * 1024

        async def fetch(url: str) -> None:
            nonlocal remaining_bytes
            async with semaphore:
                time_left = deadline - loop.time()
                if time_left <= 0 or remaining_bytes <= 0:
                    return
                try:
                    async with self.session.get(
                        url, allow_redirects=False, timeout=aiohttp.ClientTimeout(total=time_left)
                    ) as response:
                        mime = response.content_type
                        if response.status != 200 or mime not in ("image/jpeg", "image/png", "image/webp"):
                            return
                        content = await read_response_bytes(response, 256 * 1024)
                except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
                    return
                valid = (
                    content.startswith(b"\xff\xd8\xff") and content.endswith(b"\xff\xd9")
                    if mime == "image/jpeg"
                    else content.startswith(b"\x89PNG\r\n\x1a\n") and content.endswith(b"IEND\xaeB`\x82")
                    if mime == "image/png"
                    else content.startswith(b"RIFF") and content[8:12] == b"WEBP"
                )
                if valid and len(content) <= remaining_bytes:
                    remaining_bytes -= len(content)
                    images[url] = f"data:{mime};base64," + base64.b64encode(content).decode("ascii")

        await asyncio.gather(*(fetch(url) for url in candidates))
        return images

    @staticmethod
    def _markdown_cell(value: str) -> str:
        return str(value).replace("|", "\\|").replace("\n", " ")

    def _dlc_table(self, items) -> str:
        lines = ["| DLC 名称 | 现价 | 折扣 |", "| --- | ---: | ---: |"]
        for item in items:
            price = f"￥{(item.final_price or 0) // 100}" if item.final_price is not None else ""
            discount = f"-{item.discount}%" if (item.discount or 0) > 0 else ""
            lines.append(
                f"| {self._markdown_cell(item.name or '未知')} "
                f"| {self._markdown_cell(price)} "
                f"| {self._markdown_cell(discount)} |"
            )
        return "\n".join(lines)

    async def _get_dlc_market_list(self, dlc_type: int | None = None):
        if dlc_type is None:
            return await self.dlc_service.all_dlcs()
        if dlc_type in {0, 1, 2, 3, 4, 5, 6}:
            return await self.dlc_service.dlcs(dlc_type)
        raise ValueError("dlc_type 必须在 0..6 或为空")

    async def _render_dlc_cards(self, items, title: str):
        headers = [item.header_image_url or "" for item in items]
        embedded = await self._embed_dlc_headers(headers)
        mapped = [
            {
                "name": item.name or "",
                "desc": item.description or "",
                "header_image": embedded.get(header, ""),
                "price_str": f"￥{(item.final_price or 0) // 100}" if item.final_price is not None else "",
                "original_price_str": f"￥{(item.original_price or 0) // 100}"
                if item.original_price is not None
                else "",
                "discount": item.discount or 0,
            }
            for item, header in zip(items, headers)
        ]
        template = """
<meta charset="utf-8">
<style>
  html, body { margin:0; padding:0; width:760px; background:#101214; }
  * { box-sizing:border-box; }
  .dlc-list {
    width:760px; padding:24px; color:#efede8; background:#101214;
    font-family:"Segoe UI","Microsoft YaHei UI",sans-serif;
  }
  .dlc-title { margin:0 0 20px; font-size:24px; line-height:32px; font-weight:500; }
  .dlc-title::after { content:""; display:block; width:28px; height:2px; margin-top:8px; background:#e65b64; }
  .dlc-grid { display:grid; gap:12px; }
  .dlc-card {
    display:flex; gap:16px; padding:16px; overflow:hidden;
    border:1px solid rgba(239,237,232,.09); border-radius:12px; background:#181b1f;
  }
  .dlc-image { width:216px; height:100px; flex:0 0 216px; border-radius:8px; object-fit:cover; background:#23262b; }
  .dlc-meta { flex:1; min-width:0; }
  .dlc-name { overflow:hidden; font-size:16px; line-height:24px; font-weight:500; text-overflow:ellipsis; white-space:nowrap; }
  .dlc-desc {
    display:-webkit-box; margin-top:4px; overflow:hidden; color:#a4a5a8; font-size:13px; line-height:20px;
    -webkit-line-clamp:2; -webkit-box-orient:vertical; text-overflow:ellipsis;
  }
  .dlc-price { display:flex; align-items:baseline; gap:12px; margin-top:8px; font-variant-numeric:tabular-nums; }
  .dlc-now { font-size:16px; font-weight:500; }
  .dlc-old { color:#85878b; font-size:13px; text-decoration:line-through; }
  .dlc-off { color:#e65b64; font-size:13px; }
</style>
<div class="dlc-list">
  <div class="dlc-title">{{ title|e }}</div>
  <div class="dlc-grid">
    {% for it in items %}
    <div class="dlc-card">
      {% if it.header_image %}<img class="dlc-image" src="{{ it.header_image|e }}" alt="" />{% endif %}
      <div class="dlc-meta">
        <div class="dlc-name">{{ it.name|e }}</div>
        <div class="dlc-desc">{{ it.desc|e }}</div>
        <div class="dlc-price">
          <span class="dlc-now">{{ it.price_str|e }}</span>
          {% if it.discount and it.discount > 0 %}
          <span class="dlc-old">{{ it.original_price_str|e }}</span>
          <span class="dlc-off">-{{ it.discount|e }}%</span>
          {% endif %}
        </div>
      </div>
    </div>
    {% endfor %}
  </div>
</div>
"""
        return await self.html_render(
            template,
            {"items": mapped, "title": title},
            options={"type": "jpeg", "quality": 92, "full_page": True, "omit_background": False},
        )

    async def tmpdlc_list(self, event: AstrMessageEvent):
        async for result in self._show_dlc(event, None):
            yield result

    async def tmpdlc_category(self, event: AstrMessageEvent):
        dlc_type = self.DLC_TEXT_COMMAND_TYPES[command_text(event).lower()]
        async for result in self._show_dlc(event, dlc_type):
            yield result

    async def tmpdlc_help(self, event: AstrMessageEvent):
        help_text = (
            "DLC 查询帮助\n"
            "DLC 全部 / DLC 列表：查询全部 DLC（不传 type）\n"
            "DLC 地图：仅查询地图 DLC（type=1）\n"
            "DLC 帮助：显示本帮助\n\n"
            "Go 版 接口 分类：\n"
            "0 玩法\n1 地图\n2 货物\n3 挂车\n4 改装/内饰\n5 涂装\n6 免费"
        )
        if not supports_button_callbacks(event):
            help_text += (
                "\n\n可用命令:\n"
                "DLC 全部 / DLC 列表\n"
                "DLC 地图 / DLC 玩法 / DLC 货物 / DLC 挂车\n"
                "DLC 改装/内饰 / DLC 涂装 / DLC 免费"
            )
            yield MessageEventResult().message(help_text).use_t2i(False)
            return

        def make_button(button_id: str, label: str) -> Button:
            return Button(
                id=button_id,
                label=label,
                action=Button.CallbackAction(data={}),
                style=Button.Style.PRIMARY,
            )

        rows = [
            [("tmp-bot:dlc_all", "DLC 全部"), ("tmp-bot:dlc_map", "DLC 地图"), ("tmp-bot:dlc_type_0", "DLC 玩法")],
            [
                ("tmp-bot:dlc_type_2", "DLC 货物"),
                ("tmp-bot:dlc_type_3", "DLC 挂车"),
                ("tmp-bot:dlc_type_4", "DLC 改装/内饰"),
            ],
            [("tmp-bot:dlc_type_5", "DLC 涂装"), ("tmp-bot:dlc_type_6", "DLC 免费")],
        ]
        buttons = [
            ActionRow(
                buttons=[make_button(button_id, label) for button_id, label in row],
                action_timeout=300,
                fallback_text="当前平台不支持按钮，请直接发送命令：" + "、".join(label for _, label in row) + "。",
            )
            for row in rows
        ]
        result = MessageEventResult()
        result.chain = [Plain(help_text), *buttons]
        yield result.use_t2i(False)

    async def _show_dlc(self, event: AstrMessageEvent, dlc_type: int | None, force_text: bool = False):
        self.log.debug(f"DLC列表: 开始查询，type={dlc_type if dlc_type is not None else '全部'}")
        try:
            items = await self._get_dlc_market_list(dlc_type)
        except PluginError as exc:
            self.log.warning(f"DLC列表: 查询失败: {exc}")
            yield event.plain_result(f"查询DLC列表失败: {exc}")
            return
        self.log.debug(f"DLC列表: 接口 返回 {len(items)} 条数据")
        if not items:
            self.log.debug("DLC列表: 接口 的 data 为空数组，因此回复暂无数据")
            yield event.plain_result("暂无数据")
            return
        title = "全部 DLC" if dlc_type is None else f"{self.DLC_TYPE_NAMES[dlc_type]} DLC"
        text = f"{title}\n{self._dlc_table(items)}"
        get_interaction = getattr(event, "get_button_interaction", None)
        is_button_interaction = callable(get_interaction) and get_interaction() is not None
        get_platform = getattr(event, "get_platform_name", None)
        platform = get_platform() if callable(get_platform) else ""
        if not platform:
            get_platform = getattr(event, "get_platform_id", None)
            platform = get_platform() if callable(get_platform) else ""
        is_qq_official = platform in {"qq_official", "qq_official_webhook"}
        is_onebot = platform == "aiocqhttp"
        image_enabled = self._cfg_bool("display", "dlc_list_image", False)
        self.log.debug(
            "DLC列表: 输出决策 "
            f"platform={platform or 'unknown'} force_text={force_text} "
            f"button_interaction={is_button_interaction} image_config={image_enabled}"
        )
        should_render_cards = is_onebot or is_qq_official or image_enabled
        if should_render_cards and not force_text and not is_button_interaction:
            try:
                url = await self._render_dlc_cards(items, title)
                if isinstance(url, str) and url:
                    yield event.chain_result([Image.fromURL(url)])
                    return
            except Exception as exc:
                logger.warning(f"DLC列表图片渲染失败: {exc}")
            if not is_onebot:
                image = await self._render_text_to_image(text)
                if isinstance(image, (bytes, bytearray)):
                    yield event.chain_result([Image.fromBytes(image)])
                    return
                if isinstance(image, str) and image.startswith("http"):
                    yield event.chain_result([Image.fromURL(image)])
                    return
        if force_text or is_button_interaction or is_qq_official or is_onebot:
            self.log.debug("DLC列表: 使用纯文本并显式 use_t2i(False)")
            yield MessageEventResult().message(text).use_t2i(False)
        else:
            yield event.plain_result(text)
