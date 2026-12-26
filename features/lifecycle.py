"""Plugin configuration and HTTP session lifecycle."""

import asyncio
import os
from typing import Any, Dict, Optional

import aiohttp

from ..clients.map_provider import MapProvider
from ..clients.tmp_api import TMPAPIClient
from ..config.settings import PluginSettings
from ..core.http import HttpClient
from ..core.logging import PluginLogger
from ..repositories.bindings import BindingRepository
from ..services.location import LocationService
from ..services.dlc import DlcService
from ..services.event import EventService
from ..services.footprint import FootprintService
from ..services.map import MapService
from ..services.news import NewsService
from ..services.player import PlayerService
from ..services.ranking import RankingService
from ..services.server import ServerService
from ..services.violation import ViolationService
from ..services.version import VersionService
from ..services.vtc import VtcService
from .astrbot_compat import StarTools, logger
from .shared import PLUGIN_ROOT


class LifecycleMixin:
    def __init__(self, context, config=None):
        super().__init__(context)
        self.session: aiohttp.ClientSession | None = None
        self.config = config or {}
        self.settings = PluginSettings.from_mapping(self.config)
        self.log = PluginLogger(logger, self.settings.log_level)
        self.http_client = HttpClient(self.settings.http, self.log)
        self.tmp_api = TMPAPIClient(self.http_client, self.settings.tmp_api)
        self.map_provider = MapProvider(self.http_client, self.settings.map)
        self._translate_cache: Dict[str, str] = {}
        self._short_link_cache: Dict[tuple[str, str], str] = {}
        self._location_maps_loaded: bool = False

        self._load_location_maps()
        try:
            data_dir = StarTools.get_data_dir("astrbot_plugin_tmp_bot")
            os.makedirs(data_dir, exist_ok=True)
            bind_path = self.config.get("bind_file") or os.path.join(
                data_dir,
                "tmp_bindings.json",
            )
            data_dir = os.path.abspath(os.fspath(data_dir))
            configured_path = str(bind_path)
            candidate = (
                os.path.join(data_dir, configured_path) if not os.path.isabs(configured_path) else configured_path
            )
            candidate = os.path.abspath(candidate)
            try:
                common = os.path.commonpath((data_dir, candidate))
            except ValueError:
                common = ""
            if common != data_dir:
                logger.warning("绑定文件路径超出插件数据目录，已回退到默认路径")
                candidate = os.path.join(data_dir, "tmp_bindings.json")
            os.makedirs(os.path.dirname(candidate), exist_ok=True)
            self.bind_file = candidate
        except Exception:
            fallback_data_dir = os.path.join(
                PLUGIN_ROOT,
                "data",
                "plugin_data",
                "astrbot_plugin_tmp_bot",
            )
            os.makedirs(fallback_data_dir, exist_ok=True)
            self.bind_file = os.path.join(fallback_data_dir, "tmp_bindings.json")

        self._tmp_update_state_file = os.path.join(
            os.path.dirname(os.path.abspath(self.bind_file)),
            "tmp_plugin_update_state.json",
        )
        self._tmp_update_state: Dict[str, Any] = {}
        self._tmp_update_groups: Dict[str, Dict[str, str]] = {}
        self._tmp_session_routes: Dict[str, Dict[str, str]] = {}
        self._tmp_update_task: Optional[asyncio.Task] = None
        self._news_update_task: Optional[asyncio.Task] = None
        self._notify_owner_token = f"{os.getpid()}-{id(self)}"
        self._notify_state_lock = asyncio.Lock()
        self.binding_repository = BindingRepository(self.bind_file, self.log)
        self.map_service = MapService(self.map_provider)
        self.player_service = PlayerService(self.tmp_api, self.map_service)
        self.location_service = LocationService(self.tmp_api, self.map_service)
        self.server_service = ServerService(self.tmp_api)
        self.violation_service = ViolationService(self.tmp_api)
        self.event_service = EventService(self.tmp_api)
        self.vtc_service = VtcService(self.tmp_api)
        self.ranking_service = RankingService(self.tmp_api)
        self.dlc_service = DlcService(self.tmp_api)
        self.footprint_service = FootprintService(self.tmp_api, self.map_service)
        self.version_service = VersionService(self.tmp_api)
        self.news_service = NewsService(self.tmp_api)

    def _cfg_value(self, section: str, key: str, default: Any) -> Any:
        values = self.config.get(section)
        if not isinstance(values, dict):
            return default
        return values.get(key, default)

    def _cfg_bool(self, section: str, key: str, default: bool) -> bool:
        v = self._cfg_value(section, key, default)
        if isinstance(v, bool):
            return v
        if isinstance(v, (int, float)):
            return bool(v)
        if isinstance(v, str):
            normalized = v.strip().lower()
            if normalized in {"1", "true", "yes", "on", "是", "开启", "启用"}:
                return True
            if normalized in {"0", "false", "no", "off", "否", "关闭", "禁用", ""}:
                return False
        return default

    def _cfg_str(self, section: str, key: str, default: str) -> str:
        v = self._cfg_value(section, key, default)
        if v is None:
            return default
        if isinstance(v, (list, tuple, set)):
            return "\n".join(str(item) for item in v)
        return str(v)

    def _claim_notify_owner(self) -> None:
        """登记本实例为自动检测的唯一持有者，被顶替的旧实例会在下一轮检测时退出循环。"""
        try:
            with open(self._tmp_update_state_file + ".owner", "w", encoding="utf-8") as f:
                f.write(self._notify_owner_token)
        except Exception as exc:
            logger.warning(f"登记自动检测实例失败: {exc}")

    def _is_notify_owner(self) -> bool:
        """插件被重复实例化（如热重载未终止旧实例）时，只有最后登记的实例继续自动检测。"""
        try:
            with open(self._tmp_update_state_file + ".owner", "r", encoding="utf-8") as f:
                return f.read().strip() == self._notify_owner_token
        except Exception as exc:
            logger.warning(f"读取自动检测实例所有权失败，当前实例停止检测: {exc}")
            return False

    async def initialize(self):
        if self.session is not None and not self.session.closed:
            return
        self.session = await self.http_client.start()
        self.log.info(f"接口: {self.settings.tmp_api.base_url}; 地图资源: {self.settings.map.base_url}")
        self._load_tmp_update_state()
        self._restore_qq_official_sessions()
        self._claim_notify_owner()
        self._start_tmp_update_task()
        self._start_news_update_task()

    async def terminate(self):
        """插件卸载时的清理工作：停止后台任务、保存状态并关闭HTTP会话。"""
        update_tasks = (self._tmp_update_task, self._news_update_task)
        self._tmp_update_task = None
        self._news_update_task = None
        try:
            for update_task in update_tasks:
                if update_task is not None:
                    update_task.cancel()
                    try:
                        await update_task
                    except asyncio.CancelledError:
                        pass
            if self._tmp_update_state or self._tmp_update_groups:
                self._save_tmp_update_state()
        finally:
            await self.http_client.close()
            self.session = None
        logger.info("TMP Bot 插件已卸载")
