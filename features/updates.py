"""TruckersMP plugin version checks and group notifications."""

import asyncio
import json
import os
import re
import shutil
import tempfile
import time
from typing import Any, Dict, List, Optional, Tuple

from ..core.exceptions import HttpStatusError
from .astrbot_compat import AstrMessageEvent, MessageEventResult, logger


class UpdateMixin:
    TMP_UPDATE_MAX_NOTIFY_ATTEMPTS = 10
    QQ_OFFICIAL_PLATFORM_NAMES = {"qq_official", "qq_official_webhook"}

    @staticmethod
    def _as_config_bool(value: Any, default: bool) -> bool:
        """更宽容地解析布尔配置（兼容 WebUI 传入的 "true"/"false" 字符串）。"""
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return bool(value)
        if isinstance(value, str):
            s = value.strip().lower()
            if s in ("1", "true", "yes", "on", "是", "开启", "启用"):
                return True
            if s in ("0", "false", "no", "off", "否", "关闭", "禁用"):
                return False
        return default

    def _tmp_update_enabled(self) -> bool:
        return self._as_config_bool(self._cfg_value("update_notify", "enable", False), False)

    def _tmp_update_notify_first_run(self) -> bool:
        return self._as_config_bool(self._cfg_value("update_notify", "notify_first_run", False), False)

    def _tmp_update_interval_seconds(self) -> int:
        try:
            minutes = int(self._cfg_value("update_notify", "interval_minutes", 30))
        except Exception:
            minutes = 30
        if minutes < 5:
            minutes = 5
        return minutes * 60

    def _tmp_update_send_delay(self) -> float:
        try:
            delay = float(self._cfg_value("update_notify", "send_delay_seconds", 2))
        except Exception:
            delay = 2.0
        return min(max(delay, 0.0), 30.0)

    def _parse_tmp_update_includes(self) -> set:
        """解析「接收更新通知的群号」，支持中英文逗号、空格、换行分隔。"""
        raw = self._cfg_str("update_notify", "include_groups", "")
        raw = re.sub(r"#[^\n]*", "", raw)
        includes = set()
        for chunk in re.split(r"[,，;；\s]+", raw):
            item = chunk.strip()
            if not item or item.startswith("#"):
                continue
            if item.startswith("群") and item[1:].isdigit():
                item = item[1:]
            includes.add(item)
        return includes

    @staticmethod
    def _tmp_update_origin_group_id(origin: str) -> str:
        parts = str(origin).split(":")
        if len(parts) >= 3:
            return parts[2].split("_")[-1]
        return ""

    @staticmethod
    def _tmp_update_group_key(origin: str, info: Dict[str, str]) -> str:
        """同一平台实例的同一目标共用发送记录，不受 unique_session 影响。"""
        parts = origin.split(":", 2)
        platform_id = str(info.get("platform_id") or (parts[0] if parts else ""))
        message_type = str(
            info.get("message_type") or (parts[1] if len(parts) == 3 else "GroupMessage")
        )
        target_id = str(
            info.get("target_id")
            or info.get("group_id")
            or (parts[2] if len(parts) == 3 else "")
        )
        return f"{platform_id}:{message_type}:{target_id}"

    @staticmethod
    def _remember_qq_official_scene(platform: Any, target_id: str, scene: str) -> bool:
        """通过适配器公开到实例的兼容接口恢复场景，不写入或复用 msg_id。"""
        remember_scene = getattr(platform, "remember_session_scene", None)
        scenes = getattr(platform, "_session_scene", None)
        if not target_id or scene not in {"group", "channel", "friend"}:
            return False
        if not callable(remember_scene) or not isinstance(scenes, dict):
            return False
        if scenes.get(target_id) != scene:
            remember_scene(target_id, scene)
        return True

    def _restore_qq_official_sessions(self) -> None:
        """在适配器已加入平台管理器后，恢复本插件确认过的会话场景。"""
        manager = getattr(self.context, "platform_manager", None)
        get_insts = getattr(manager, "get_insts", None)
        if not callable(get_insts):
            return
        restored = 0
        for platform in get_insts() or []:
            try:
                meta = platform.meta()
            except Exception as exc:
                logger.debug(f"读取平台元数据失败，暂不恢复 QQ 会话: {exc}")
                continue
            if getattr(meta, "name", "") not in self.QQ_OFFICIAL_PLATFORM_NAMES:
                continue
            platform_id = str(getattr(meta, "id", "") or "")
            for info in self._tmp_session_routes.values():
                if str(info.get("platform_id") or "") != platform_id:
                    continue
                target_id = str(info.get("target_id") or info.get("group_id") or "")
                scene = str(info.get("scene") or "")
                if self._remember_qq_official_scene(platform, target_id, scene):
                    restored += 1
        if restored:
            logger.info(f"已恢复 {restored} 条 QQ 官方会话路由")

    async def _send_tmp_update_message(
        self,
        origin: str,
        info: Dict[str, str],
        message: MessageEventResult,
    ) -> bool:
        target = self._tmp_update_group_key(origin, info)
        platform_id, message_type, target_id = target.split(":", 2)
        get_platform = getattr(self.context, "get_platform_inst", None)
        platform = get_platform(platform_id) if callable(get_platform) else None
        if platform is not None and platform.meta().name in self.QQ_OFFICIAL_PLATFORM_NAMES:
            scene = str(info.get("scene") or "")
            scenes = getattr(platform, "_session_scene", {})
            scene = scene or str(scenes.get(target_id) or "")
            if scene not in {"group", "channel", "friend"}:
                raise RuntimeError("QQ 会话场景未确认，请在目标群或频道重新发送一条消息后再试")
            valid_scenes = {"GroupMessage": {"group", "channel"}, "FriendMessage": {"friend"}}
            if scene not in valid_scenes.get(message_type, set()):
                raise RuntimeError(f"QQ 会话类型与场景不匹配: {message_type}/{scene}")
            if not self._remember_qq_official_scene(platform, target_id, scene):
                raise RuntimeError("当前 AstrBot 的 QQ 官方适配器不支持会话场景恢复")
            if scene == "group" and not getattr(platform, "_allow_group_proactive_send", False):
                raise RuntimeError("当前 QQ 官方适配器未允许普通群主动发送")
            cached_msg_id = getattr(platform, "_session_last_message_id", {}).get(target_id)
            if scene == "channel" and not cached_msg_id:
                raise RuntimeError("当前 AstrBot 版本对 QQ 频道主动发送仍要求新的 msg_id")
        return await self.context.send_message(target, message)

    @staticmethod
    def _tmp_version_key(snapshot: Optional[Dict[str, Any]]) -> Tuple[str, str, str]:
        if not isinstance(snapshot, dict):
            return ("", "", "")
        return (
            str(snapshot.get("name") or ""),
            str(snapshot.get("ets2") or ""),
            str(snapshot.get("ats") or ""),
        )

    @classmethod
    def _format_tmp_update_message(cls, snapshot: Dict[str, Any]) -> str:
        official = snapshot.get("official")
        if isinstance(official, dict):
            current_ets2 = official.get("ets2")
            current_ats = official.get("ats")
        else:
            # Backward compatibility with update state saved by older versions.
            current_ets2 = official
            current_ats = None
        lines = [
            "检测到联机插件有更新!",
            f"联机插件版本: {snapshot.get('name') or '未知'}",
            f"支持欧卡版本: {snapshot.get('ets2') or '未知'}",
            f"支持美卡版本: {snapshot.get('ats') or '未知'}",
            f"当前欧卡版本: {current_ets2 or '未知'}",
            f"当前美卡版本: {current_ats or '未知'}",
        ]
        supported_ets2 = str(snapshot.get("ets2") or "").strip()
        supported_ats = str(snapshot.get("ats") or "").strip()
        official_ets2 = str(current_ets2 or "").strip()
        official_ats = str(current_ats or "").strip()
        if any(
            supported and official and supported != official
            for supported, official in (
                (supported_ets2, official_ets2),
                (supported_ats, official_ats),
            )
        ):
            lines.extend(["-----------------------------", "插件支持版本与当前游戏版本不匹配"])
        return "\n".join(lines)

    def _load_tmp_update_state(self) -> None:
        self._tmp_update_state = {}
        self._tmp_update_groups = {}
        self._tmp_session_routes = {}
        try:
            if os.path.exists(self._tmp_update_state_file):
                if os.path.getsize(self._tmp_update_state_file) > 2 * 1024 * 1024:
                    raise ValueError("更新状态文件超过大小限制")
                with open(self._tmp_update_state_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self._tmp_update_state = data
        except Exception as e:
            logger.error(f"读取联机插件更新状态失败: {e}")

        groups = self._tmp_update_state.get("groups")
        if isinstance(groups, dict):
            for origin, info in groups.items():
                if not isinstance(origin, str) or not isinstance(info, dict):
                    continue
                group_id = str(info.get("group_id") or self._tmp_update_origin_group_id(origin) or "")
                if not group_id:
                    continue
                parts = origin.split(":", 2)
                route = {
                    "platform_id": str(info.get("platform_id") or origin.split(":", 1)[0]),
                    "group_id": group_id,
                    "target_id": str(info.get("target_id") or group_id),
                    "message_type": str(
                        info.get("message_type") or (parts[1] if len(parts) == 3 else "GroupMessage")
                    ),
                    "scene": str(info.get("scene") or ""),
                    "name": str(info.get("name") or ""),
                }
                valid_scenes = {"GroupMessage": {"", "group", "channel"}, "FriendMessage": {"", "friend"}}
                if route["scene"] not in valid_scenes.get(route["message_type"], set()):
                    route["scene"] = ""
                self._tmp_update_groups[origin] = route
                route_key = self._tmp_update_group_key(origin, route)
                self._tmp_session_routes[route_key] = dict(route)

        routes = self._tmp_update_state.get("routes")
        if isinstance(routes, dict):
            for origin, info in routes.items():
                if not isinstance(origin, str) or not isinstance(info, dict):
                    continue
                target_id = str(info.get("target_id") or info.get("group_id") or "")
                platform_id = str(info.get("platform_id") or "")
                message_type = str(info.get("message_type") or "")
                scene = str(info.get("scene") or "")
                if not target_id or not platform_id or message_type not in {"GroupMessage", "FriendMessage"}:
                    continue
                valid_scenes = {"GroupMessage": {"", "group", "channel"}, "FriendMessage": {"", "friend"}}
                if scene not in valid_scenes.get(message_type, set()):
                    continue
                route_key = f"{platform_id}:{message_type}:{target_id}"
                self._tmp_session_routes[route_key] = {
                    "platform_id": platform_id,
                    "group_id": str(info.get("group_id") or ""),
                    "target_id": target_id,
                    "message_type": message_type,
                    "scene": scene,
                    "name": str(info.get("name") or ""),
                }

        last = self._tmp_update_state.get("last_snapshot")
        if isinstance(last, dict) and last.get("name"):
            logger.info(
                "联机插件版本基线: "
                f"{last.get('name')}（欧卡 {last.get('ets2') or '未知'} / 美卡 {last.get('ats') or '未知'}）"
            )

    def _reload_tmp_update_state(self) -> None:
        """检测前重新读取磁盘状态，避免多个插件实例共用状态文件时重复推送。"""
        try:
            with open(self._tmp_update_state_file, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            return
        if isinstance(data, dict):
            self._tmp_update_state = data

    def _save_tmp_update_state(self) -> None:
        try:
            self._tmp_update_state["schema"] = 2
            self._tmp_update_state["groups"] = self._tmp_update_groups
            self._tmp_update_state["routes"] = self._tmp_session_routes
            directory = os.path.dirname(self._tmp_update_state_file)
            if directory:
                os.makedirs(directory, exist_ok=True)
            backup = self._tmp_update_state_file + ".bak"
            if os.path.exists(self._tmp_update_state_file) and not os.path.exists(backup):
                shutil.copy2(self._tmp_update_state_file, backup)
            tmp_path = None
            try:
                with tempfile.NamedTemporaryFile(
                    mode="w",
                    encoding="utf-8",
                    dir=directory,
                    prefix=".tmp-update-",
                    delete=False,
                ) as f:
                    tmp_path = f.name
                    json.dump(self._tmp_update_state, f, ensure_ascii=False, indent=2)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp_path, self._tmp_update_state_file)
                tmp_path = None
            finally:
                if tmp_path is not None:
                    os.unlink(tmp_path)
        except Exception as e:
            logger.error(f"保存联机插件更新状态失败: {e}")

    @staticmethod
    def _qq_official_event_scene(event: Any) -> str:
        """只根据 QQ 原始事件确认场景，不能由 GroupMessage 推断普通群。"""
        message_obj = getattr(event, "message_obj", None)
        raw = getattr(message_obj, "raw_message", None)
        raw_name = type(raw).__name__
        interaction_scene = getattr(raw, "scene", None)
        if raw_name == "Interaction":
            return {"group": "group", "guild": "channel", "c2c": "friend"}.get(interaction_scene, "")
        if raw_name.endswith("GroupMessage") and getattr(raw, "group_openid", None):
            return "group"
        if raw_name in {"Message", "PatchedMessage"} and getattr(raw, "channel_id", None):
            return "channel"
        if raw_name in {"DirectMessage", "PatchedDirectMessage", "C2CMessage", "PatchedC2CMessage"}:
            return "friend"
        return ""

    def _remember_tmp_update_group(self, event: Any) -> None:
        """记录真实会话目标和 QQ 场景；unique_session 只影响原始 UMO，不影响路由。"""
        try:
            get_platform_name = getattr(event, "get_platform_name", None)
            platform_name = get_platform_name() if callable(get_platform_name) else ""
            if platform_name == "discord":
                return
            get_group_id = getattr(event, "get_group_id", None)
            group_id = str(get_group_id() if callable(get_group_id) else "" or "")
            get_message_type = getattr(event, "get_message_type", None)
            message_type_obj = get_message_type() if callable(get_message_type) else None
            message_type = str(getattr(message_type_obj, "value", message_type_obj or "GroupMessage"))
            get_sender_id = getattr(event, "get_sender_id", None)
            sender_id = str(get_sender_id() if callable(get_sender_id) else "" or "")
            target_id = group_id or sender_id
            if not target_id:
                return
            origin = str(getattr(event, "unified_msg_origin", "") or "")
            if not origin:
                session = getattr(event, "session", None)
                if session is not None:
                    origin = str(session)
            if not origin:
                return
            platform_id = ""
            get_platform_id = getattr(event, "get_platform_id", None)
            if callable(get_platform_id):
                platform_id = str(get_platform_id() or "")
            route_key = f"{platform_id or origin.split(':', 1)[0]}:{message_type}:{target_id}"
            previous = self._tmp_session_routes.get(route_key) or {}
            scene = self._qq_official_event_scene(event) if platform_name in self.QQ_OFFICIAL_PLATFORM_NAMES else ""
            info = {
                "platform_id": platform_id or origin.split(":", 1)[0],
                "group_id": group_id,
                "target_id": target_id,
                "message_type": message_type,
                "scene": scene or str(previous.get("scene") or ""),
                "name": str(previous.get("name") or ""),
            }
            changed = previous != info
            self._tmp_session_routes[route_key] = info
            if group_id:
                changed = changed or self._tmp_update_groups.get(route_key) != info
                self._tmp_update_groups[route_key] = dict(info)
            if changed:
                self._save_tmp_update_state()
        except Exception as exc:
            logger.debug(f"记录更新通知会话失败: {exc}")

    async def _discover_tmp_update_groups(self) -> Dict[str, Dict[str, str]]:
        """获取需要推送的群会话。

        优先使用 aiocqhttp(OneBot) 的 get_group_list（能拿到机器人所在的全部群），
        同时合并从历史消息中记录到的群；如果某个平台能成功拉到群列表，则以实时列表为准，
        避免机器人退群后仍向旧群重试。
        """
        known: Dict[str, Dict[str, str]] = {}
        for origin, info in self._tmp_update_groups.items():
            if origin and info.get("group_id"):
                known[origin] = dict(info)

        live: Dict[str, Dict[str, str]] = {}
        confirmed_platforms = set()
        allowed_platforms = set()
        insts = []
        try:
            manager = getattr(self.context, "platform_manager", None)
            if manager is not None:
                insts = manager.get_insts() or []
        except Exception as e:
            logger.warning(f"获取平台列表失败，暂不发送联机插件更新通知: {e}")
            return {}

        for platform in insts:
            try:
                meta = platform.meta()
            except Exception as exc:
                logger.debug(f"读取平台元数据失败，跳过该平台: {exc}")
                continue
            platform_name = getattr(meta, "name", "")
            platform_id = str(getattr(meta, "id", "") or "")
            if not platform_id or not platform_name or platform_name == "discord":
                continue
            allowed_platforms.add(platform_id)
            if platform_name != "aiocqhttp":
                continue
            bot = getattr(platform, "bot", None)
            if bot is None or not hasattr(bot, "call_action"):
                continue
            try:
                group_list = await asyncio.wait_for(bot.call_action(action="get_group_list"), timeout=15)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.warning(f"获取群列表失败（平台 {platform_id}），将使用已记录的群: {e}")
                continue
            if not isinstance(group_list, list):
                logger.warning(f"群列表接口返回格式异常（平台 {platform_id}），将使用已记录的群")
                continue
            confirmed_platforms.add(platform_id)
            for item in group_list:
                if not isinstance(item, dict):
                    continue
                group_id = item.get("group_id") or item.get("groupId")
                if group_id is None:
                    continue
                group_id = str(group_id)
                origin = f"{platform_id}:GroupMessage:{group_id}"
                live[origin] = {
                    "platform_id": platform_id,
                    "group_id": group_id,
                    "name": str(item.get("group_name") or item.get("groupName") or ""),
                }

        # 按发送时实际使用的会话前缀过滤，兼容修复前保存的 Discord 频道。
        groups = {}
        for origin, info in known.items():
            platform_id = origin.split(":", 1)[0]
            if platform_id in allowed_platforms and platform_id not in confirmed_platforms:
                groups[origin] = info
        groups.update(live)
        self._tmp_update_groups = dict(groups)
        return groups

    def _is_tmp_update_group_allowed(
        self,
        origin: str,
        info: Dict[str, str],
        includes: set,
    ) -> bool:
        """名单留空表示不限制；填写后仅命中名单的群接收通知。"""
        if not includes:
            return True
        group_id = str(info.get("group_id") or "")
        platform_id = str(info.get("platform_id") or "")
        candidates = {origin, group_id}
        if platform_id and group_id:
            candidates.add(f"{platform_id}:GroupMessage:{group_id}")
            candidates.add(f"{platform_id}:{group_id}")
        if platform_id:
            candidates.add(f"{platform_id}:*")
        candidates.add("*")
        return bool(candidates & includes)

    async def _fetch_tmp_plugin_version(self) -> Optional[Dict[str, Any]]:
        try:
            return await self.version_service.snapshot()
        except HttpStatusError as exc:
            if exc.status == 404:
                logger.warning("当前 接口 部署未提供 /api/v1/other/tmpVersion；自动更新检测暂不可用")
            else:
                logger.warning(f"检测联机插件版本请求异常: HTTP {exc.status}: {exc.path}")
            return None
        except Exception as exc:
            logger.warning(f"检测联机插件版本请求异常: {type(exc).__name__}: {exc}")
            return None

    def _start_tmp_update_task(self) -> None:
        if not self._tmp_update_enabled():
            logger.info("联机插件自动更新检测已关闭")
            return
        if self._tmp_update_task and not self._tmp_update_task.done():
            return
        self._tmp_update_task = asyncio.create_task(self._tmp_update_loop())
        logger.info(f"联机插件自动更新检测已启动，检测间隔 {self._tmp_update_interval_seconds() // 60} 分钟")

    async def _tmp_update_loop(self) -> None:
        try:
            await asyncio.sleep(min(30, self._tmp_update_interval_seconds()))
            while True:
                try:
                    if not self._is_notify_owner():
                        logger.info("已有新插件实例接管联机插件自动检测，本实例退出检测循环")
                        return
                    if self._tmp_update_enabled():
                        await self._check_tmp_plugin_update()
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    logger.error(f"联机插件自动更新检测异常: {e}", exc_info=True)
                await asyncio.sleep(self._tmp_update_interval_seconds())
        except asyncio.CancelledError:
            logger.info("联机插件自动更新检测任务已停止")
            raise

    async def _check_tmp_plugin_update(self) -> None:
        async with self._notify_state_lock:
            self._reload_tmp_update_state()
            await self._check_tmp_plugin_update_locked()

    async def _check_tmp_plugin_update_locked(self) -> None:
        snapshot = await self._fetch_tmp_plugin_version()
        if not snapshot:
            return

        prev = self._tmp_update_state.get("last_snapshot")
        prev_key = self._tmp_version_key(prev)
        new_key = self._tmp_version_key(snapshot)
        now_ts = time.time()

        pending = self._tmp_update_state.get("pending")
        if not isinstance(pending, dict) or not isinstance(pending.get("snapshot"), dict):
            pending = None

        if not any(prev_key):
            logger.info(f"已记录联机插件版本基线: {new_key[0]}（欧卡 {new_key[1]} / 美卡 {new_key[2]}）")
            pending = (
                {"snapshot": snapshot, "notified": [], "attempts": 0} if self._tmp_update_notify_first_run() else None
            )
            self._tmp_update_state["last_snapshot"] = snapshot
            self._tmp_update_state["last_check_ts"] = now_ts
            self._tmp_update_state["pending"] = pending
            self._save_tmp_update_state()
            if pending:
                await self._broadcast_pending_tmp_update(pending)
            return

        if new_key != prev_key:
            logger.info(
                "检测到联机插件更新: "
                f"{prev_key[0]} -> {new_key[0]}"
                f"（欧卡 {prev_key[1]} -> {new_key[1]}，"
                f"美卡 {prev_key[2]} -> {new_key[2]}）"
            )
            pending = {"snapshot": snapshot, "notified": [], "attempts": 0}
            self._tmp_update_state["last_snapshot"] = snapshot
        else:
            logger.info(f"联机插件版本无变化: {new_key[0]}（欧卡 {new_key[1]} / 美卡 {new_key[2]}）")

        self._tmp_update_state["last_check_ts"] = now_ts
        self._tmp_update_state["pending"] = pending
        self._save_tmp_update_state()

        if pending:
            await self._broadcast_pending_tmp_update(pending)

    async def _broadcast_pending_tmp_update(self, pending: Dict[str, Any]) -> None:
        if not self._is_notify_owner():
            return
        snapshot = pending.get("snapshot") or {}
        notified = pending.get("notified")
        if not isinstance(notified, list):
            notified = []
        notified_set = {
            self._tmp_update_group_key(str(origin), self._tmp_update_groups.get(str(origin), {}))
            for origin in notified
            if origin
        }
        pending["notified"] = sorted(notified_set)
        version_key = list(self._tmp_version_key(snapshot))
        notified_versions = self._tmp_update_state.get("notified_versions")
        if not isinstance(notified_versions, dict):
            notified_versions = {}

        if not hasattr(self.context, "send_message"):
            logger.warning("当前 AstrBot 版本不允许主动发送消息，无法推送联机插件更新通知")
            return

        all_groups = await self._discover_tmp_update_groups()
        includes = self._parse_tmp_update_includes()

        groups_by_key: Dict[str, Tuple[str, Dict[str, str]]] = {}
        allowed_keys = set()
        for origin, info in all_groups.items():
            group_key = self._tmp_update_group_key(origin, info)
            groups_by_key.setdefault(group_key, (origin, info))
            if self._is_tmp_update_group_allowed(origin, info, includes):
                allowed_keys.add(group_key)

        targets: List[Tuple[str, Dict[str, str]]] = []
        blocked_count = len(groups_by_key) - len(allowed_keys)
        skipped_count = 0
        for group_key, (origin, info) in groups_by_key.items():
            if group_key not in allowed_keys:
                continue
            if group_key in notified_set or notified_versions.get(group_key) == version_key:
                skipped_count += 1
                continue
            targets.append((origin, info))

        if not targets:
            if not all_groups:
                logger.warning("未发现可用群聊，联机插件更新通知将在下次检测时重试")
                return
            logger.info(f"联机插件更新通知无需发送：已发送 {skipped_count} 个群，不在接收名单 {blocked_count} 个群")
            self._tmp_update_state["pending"] = None
            self._save_tmp_update_state()
            return

        message = self._format_tmp_update_message(snapshot)
        delay = self._tmp_update_send_delay()
        sent = 0
        failed: List[str] = []

        logger.info(
            "开始推送联机插件更新通知："
            f"目标 {len(targets)} 个群，不在接收名单 {blocked_count} 个群，"
            f"版本 {snapshot.get('name') or '未知'}"
        )

        for index, (origin, info) in enumerate(targets):
            if not self._is_notify_owner():
                return
            label = info.get("name") or info.get("group_id") or origin
            try:
                ok = await asyncio.wait_for(
                    self._send_tmp_update_message(
                        origin,
                        info,
                        MessageEventResult().message(message),
                    ),
                    timeout=30,
                )
                if ok is False:
                    raise RuntimeError("未找到匹配的平台适配器")
                group_key = self._tmp_update_group_key(origin, info)
                notified_set.add(group_key)
                notified_versions[group_key] = version_key
                self._tmp_update_state["notified_versions"] = notified_versions
                pending["notified"] = sorted(notified_set)
                self._save_tmp_update_state()
                sent += 1
                logger.info(f"已推送联机插件更新通知到群 {label}（{origin}）")
            except asyncio.CancelledError:
                raise
            except Exception as e:
                failed.append(origin)
                logger.error(f"推送联机插件更新通知到群 {label}（{origin}）失败: {e}")

            if delay > 0 and index < len(targets) - 1:
                await asyncio.sleep(delay)

        self._tmp_update_state["last_notify_ts"] = time.time()
        if failed:
            pending["attempts"] = int(pending.get("attempts") or 0) + 1
            attempts = pending["attempts"]
            if attempts >= self.TMP_UPDATE_MAX_NOTIFY_ATTEMPTS:
                logger.error(
                    "联机插件更新通知连续发送失败 "
                    f"{attempts} 次，放弃剩余 {len(failed)} 个群：" + ", ".join(failed[:10])
                )
                self._tmp_update_state["pending"] = None
            else:
                self._tmp_update_state["pending"] = pending
                logger.warning(
                    f"联机插件更新通知本轮发送完成：成功 {sent} 个，失败 {len(failed)} 个，失败的群将在下次检测时重试"
                )
        else:
            self._tmp_update_state["pending"] = None
            logger.info(f"联机插件更新通知已推送到 {sent} 个群")
        self._save_tmp_update_state()

    async def tmpversion(self, event: AstrMessageEvent):
        """[命令: 插件版本] 实时查询 TMP 联机插件版本信息。"""
        try:
            snapshot = await self.version_service.snapshot()
        except HttpStatusError as exc:
            if exc.status == 404:
                yield event.plain_result(
                    "当前 接口 部署未提供 /api/v1/other/tmpVersion；请部署包含版本接口的 Go 版后重试。"
                )
                return
            yield event.plain_result(f"查询版本信息失败：HTTP {exc.status}: {exc.path}")
            return
        except Exception as exc:
            logger.warning(f"查询联机插件版本失败: {type(exc).__name__}: {exc}")
            reason = str(exc) or type(exc).__name__
            yield event.plain_result(f"查询版本信息失败：{reason}")
            return
        if not snapshot:
            yield event.plain_result("查询版本信息失败，请稍后重试。")
            return
        message = self._format_tmp_update_message(snapshot).removeprefix("检测到联机插件有更新!\n")
        yield event.plain_result(message)
