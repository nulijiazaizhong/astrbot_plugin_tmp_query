"""Official news queries and published-poster notifications."""

import asyncio
import time
from dataclasses import asdict
from typing import Any, Dict

from ..clients.sink import SinkClient
from ..core.exceptions import HttpStatusError
from ..models.tmp import News
from .astrbot_compat import ActionRow, AstrMessageEvent, Button, Image, MessageEventResult, Plain, logger
from .shared import command_text, is_safe_http_url, supports_button_callbacks


class NewsMixin:
    _SOURCE_ALIASES = {
        "scs": "scs",
        "scs software": "scs",
        "truckersmp": "truckersmp",
        "tmp": "truckersmp",
    }

    def _news_notify_enabled(self) -> bool:
        return self._as_config_bool(self._cfg_value("news_notify", "enable", False), False)

    def _news_notify_first_run(self) -> bool:
        return self._as_config_bool(self._cfg_value("news_notify", "notify_first_run", False), False)

    def _short_link_enabled(self) -> bool:
        return self._as_config_bool(self._cfg_value("short_link", "enable", False), False)

    def _short_link_settings(self) -> tuple[str, str] | None:
        base_url = self._cfg_str("short_link", "base_url", "").strip().rstrip("/")
        token = self._cfg_str("short_link", "token", "").strip()
        if not base_url or not token:
            return None
        if not is_safe_http_url(base_url, allow_local_http=True):
            logger.warning("资讯短链 Sink 地址无效，已回退原链接")
            return None
        return base_url, token

    async def _shorten_url(self, url: str) -> str:
        if not url or not self._short_link_enabled() or not is_safe_http_url(url):
            return url
        settings = self._short_link_settings()
        if settings is None:
            return url
        base_url, token = settings
        cache_key = (base_url, url)
        cached = self._short_link_cache.get(cache_key)
        if isinstance(cached, str) and cached:
            return cached
        try:
            short = await SinkClient(self.http_client, base_url, token).shorten(url)
        except Exception as exc:
            logger.warning(f"资讯短链生成失败，回退原链接: {type(exc).__name__}: {exc}")
            return url
        if not is_safe_http_url(short, allow_local_http=True):
            logger.warning("资讯短链返回地址无效，回退原链接")
            return url
        self._short_link_cache[cache_key] = short
        return short

    def _news_update_interval_seconds(self) -> int:
        try:
            minutes = int(self._cfg_value("news_notify", "interval_minutes", 360))
        except Exception:
            minutes = 360
        return max(minutes, 30) * 60

    def _start_news_update_task(self) -> None:
        if not self._news_notify_enabled():
            logger.info("官方资讯自动更新检测已关闭")
            return
        if self._news_update_task and not self._news_update_task.done():
            return
        self._news_update_task = asyncio.create_task(self._news_update_loop())
        logger.info(f"官方资讯自动更新检测已启动，检测间隔 {self._news_update_interval_seconds() // 60} 分钟")

    async def _news_update_loop(self) -> None:
        try:
            await asyncio.sleep(min(30, self._news_update_interval_seconds()))
            while True:
                try:
                    if not self._is_notify_owner():
                        logger.info("已有新插件实例接管官方资讯自动检测，本实例退出检测循环")
                        return
                    if self._news_notify_enabled():
                        await self._check_news_update()
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    logger.error(f"官方资讯自动更新检测异常: {exc}", exc_info=True)
                await asyncio.sleep(self._news_update_interval_seconds())
        except asyncio.CancelledError:
            logger.info("官方资讯自动更新检测任务已停止")
            raise

    async def _news_result(self, item: Dict[str, Any], force_text: bool = False) -> MessageEventResult:
        article_url = await self._shorten_url(str(item.get("article_url") or item.get("link") or ""))
        if force_text:
            return MessageEventResult().message(article_url).use_t2i(False)
        image_url = str(item.get("share_url") or "")
        if not is_safe_http_url(image_url):
            image_url = str(item.get("image") or "")
        result = MessageEventResult()
        if is_safe_http_url(image_url) and is_safe_http_url(article_url):
            result.chain = [Image.fromURL(image_url), Plain(article_url)]
        else:
            text = f"{item.get('source_name') or '官方资讯'}：{item.get('title') or '无标题'}\n{item.get('description') or ''}\n{article_url}"
            result.chain = [Plain(text.strip())]
        return result.use_t2i(False)

    @staticmethod
    def _news_dict(item: News) -> Dict[str, Any]:
        return asdict(item)

    async def tmpnews_help(self, event: AstrMessageEvent):
        """[命令: 资讯] 显示 SCS 与 TMP 资讯查询按钮。"""
        help_text = "官方资讯查询\n资讯 SCS：查询 SCS Software 最新资讯\n资讯 TMP：查询 TruckersMP 最新资讯"
        if not supports_button_callbacks(event):
            yield MessageEventResult().message(help_text).use_t2i(False)
            return
        rows = [
            ("tmp-bot:news_scs", "SCS 资讯"),
            ("tmp-bot:news_tmp", "TMP 资讯"),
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
                    for button_id, label in rows
                ],
                action_timeout=300,
                fallback_text="当前平台不支持按钮，请发送 资讯 SCS 或 资讯 TMP。",
            )
        ]
        result = MessageEventResult()
        result.chain = [Plain(help_text), *buttons]
        yield result.use_t2i(False)

    async def tmpnews(self, event: AstrMessageEvent, source: str | None = None, force_text: bool = False):
        """[命令: 资讯 SCS/TMP] 查询 SCS Software 或 TruckersMP 最新资讯。"""
        if source is None:
            text = command_text(event)
            source = text[2:].strip() if text.startswith("资讯") else ""
        normalized = str(source or "").strip().lower()
        if normalized in {"", "全部", "all"}:
            if not normalized:
                async for result in self.tmpnews_help(event):
                    yield result
                return
        try:
            if normalized in {"全部", "all"}:
                items = await self.news_service.latest_all()
            else:
                source_key = self._SOURCE_ALIASES.get(normalized)
                if not source_key:
                    yield MessageEventResult().message("用法：资讯 [SCS / TMP]").use_t2i(False)
                    return
                item = await self.news_service.latest(source_key)
                items = [item] if item else []
        except HttpStatusError as exc:
            yield event.plain_result(f"查询资讯失败：HTTP {exc.status}: {exc.path}")
            return
        except Exception as exc:
            logger.warning(f"查询资讯失败: {type(exc).__name__}: {exc}")
            yield event.plain_result(f"查询资讯失败：{str(exc) or type(exc).__name__}")
            return
        if not items:
            yield event.plain_result("暂时未获取到资讯，请稍后重试。")
            return
        for item in items:
            yield await self._news_result(self._news_dict(item), force_text=force_text)

    async def _check_news_update(self) -> None:
        async with self._notify_state_lock:
            self._reload_tmp_update_state()
            try:
                items = await self.tmp_api.news_list(limit=100)
            except HttpStatusError as exc:
                logger.warning(f"检测官方资讯更新请求异常: HTTP {exc.status}: {exc.path}")
                return
            except Exception as exc:
                logger.warning(f"检测官方资讯更新请求异常: {type(exc).__name__}: {exc}")
                return

            state = self._tmp_update_state.setdefault("news", {})
            first_run = "seen" not in state
            seen = set(state.get("seen") or [])
            current_ids = {item.id for item in items}
            new_items = [self._news_dict(item) for item in reversed(items) if item.id not in seen]
            if first_run:
                new_items = new_items[-3:] if self._news_notify_first_run() else []

            pending = state.get("pending")
            if (first_run and not self._news_notify_first_run()) or (
                isinstance(pending, dict) and pending.get("kind") == "baseline" and not self._news_notify_first_run()
            ):
                pending = None
            if not isinstance(pending, dict) or not isinstance(pending.get("items"), list):
                pending = {"items": [], "notified": [], "attempts": 0, "kind": "update"}
            pending.setdefault("kind", "update")
            if first_run:
                pending["kind"] = "baseline"
            pending_items = [item for item in pending["items"] if isinstance(item, dict) and item.get("id")]
            pending_ids = {str(item["id"]) for item in pending_items}
            for item in new_items:
                if item["id"] not in pending_ids:
                    pending_items.append(item)
                    pending_ids.add(item["id"])
            pending["items"] = pending_items
            state["seen"] = sorted(current_ids)
            state["last_check_ts"] = time.time()
            state["pending"] = pending if pending_items else None
            self._save_tmp_update_state()
            if first_run:
                logger.info(f"已记录官方资讯基线，共 {len(current_ids)} 篇")
            elif new_items:
                logger.info(f"检测到 {len(new_items)} 篇新官方资讯")
            if pending_items:
                await self._broadcast_pending_news(pending)

    async def _news_poster_ready(self, item: Dict[str, Any]) -> bool:
        url = str(item.get("share_url") or "")
        if not self.session or not is_safe_http_url(url):
            return False
        try:
            async with self.session.head(url, allow_redirects=True, timeout=10) as response:
                return response.status == 200 and response.headers.get("Content-Type", "").startswith("image/")
        except Exception as exc:
            logger.info(f"资讯海报尚未发布：{item.get('id')}：{exc}")
            return False

    async def _broadcast_pending_news(self, pending: Dict[str, Any]) -> None:
        if not hasattr(self.context, "send_message"):
            logger.warning("当前 AstrBot 版本不允许主动发送消息，无法推送官方资讯")
            return
        if not self._is_notify_owner():
            return
        all_groups = await self._discover_tmp_update_groups()
        if not all_groups:
            logger.warning("未发现可用群聊，官方资讯将在下次检测时重试")
            return
        includes = self._parse_tmp_update_includes()
        groups = []
        for origin, info in all_groups.items():
            if self._is_tmp_update_group_allowed(origin, info, includes):
                groups.append((self._tmp_update_group_key(origin, info), origin, info))

        notified = set(pending.get("notified") or [])
        unavailable = set()
        failed = False
        delay = self._tmp_update_send_delay()
        for item in pending.get("items") or []:
            item_id = str(item.get("id") or "")
            if not item_id:
                continue
            if item_id not in unavailable and not await self._news_poster_ready(item):
                unavailable.add(item_id)
                logger.info(f"资讯文章或海报尚未发布，下轮重试：{item_id}")
                continue
            for group_key, origin, info in groups:
                if not self._is_notify_owner():
                    return
                notification_key = f"{group_key}:{item_id}"
                if notification_key in notified:
                    continue
                label = info.get("name") or info.get("group_id") or origin
                try:
                    ok = await asyncio.wait_for(
                        self._send_tmp_update_message(origin, info, await self._news_result(item)), timeout=30
                    )
                    if ok is False:
                        raise RuntimeError("未找到匹配的平台适配器")
                    notified.add(notification_key)
                    pending["notified"] = sorted(notified)
                    self._save_tmp_update_state()
                    logger.info(f"已推送官方资讯 {item_id} 到群 {label}")
                    if delay > 0:
                        await asyncio.sleep(delay)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    failed = True
                    logger.error(f"推送官方资讯 {item_id} 到群 {label} 失败: {exc}")

        remaining = []
        for item in pending.get("items") or []:
            item_id = str(item.get("id") or "")
            if item_id in unavailable or any(f"{group_key}:{item_id}" not in notified for group_key, _, _ in groups):
                remaining.append(item)
        if failed:
            pending["attempts"] = int(pending.get("attempts") or 0) + 1
            if pending["attempts"] >= self.TMP_UPDATE_MAX_NOTIFY_ATTEMPTS:
                logger.error(f"官方资讯通知连续发送失败 {pending['attempts']} 次，放弃剩余推送")
                remaining = []
        else:
            pending["attempts"] = 0
        self._tmp_update_state["news"]["pending"] = {"items": remaining, "notified": sorted(notified), "attempts": pending["attempts"]} if remaining else None
        self._tmp_update_state["news"]["last_notify_ts"] = time.time()
        self._save_tmp_update_state()
