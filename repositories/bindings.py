from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
import time
from pathlib import Path
from typing import Any


class BindingRepository:
    def __init__(self, path: str | Path, logger: Any = None):
        self.path = Path(path)
        self.logger = logger
        self._lock = threading.RLock()

    def _load(self) -> dict[str, Any]:
        with self._lock:
            if not self.path.exists():
                return {}
            if self.path.stat().st_size > 2 * 1024 * 1024:
                raise ValueError("绑定数据文件超过大小限制")
            with self.path.open("r", encoding="utf-8") as file:
                data = json.load(file)
            if not isinstance(data, dict):
                raise ValueError("绑定数据必须是 JSON 对象")
            return data

    def _save(self, data: dict[str, Any]) -> bool:
        temporary = None
        try:
            with self._lock:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                backup = self.path.with_suffix(".json.bak")
                if self.path.exists() and not backup.exists():
                    shutil.copy2(self.path, backup)
                with tempfile.NamedTemporaryFile(
                    mode="w",
                    encoding="utf-8",
                    dir=self.path.parent,
                    prefix=".bindings-",
                    delete=False,
                ) as file:
                    temporary = Path(file.name)
                    json.dump(data, file, ensure_ascii=False, indent=2)
                    file.flush()
                    os.fsync(file.fileno())
                os.replace(temporary, self.path)
                return True
        except (OSError, TypeError, ValueError):
            return False
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    @staticmethod
    def _legacy_key(key: str) -> str | None:
        platform, separator, user_id = key.partition(":")
        return user_id if separator and platform and user_id else None

    def record(self, key: str, *, strict: bool = False) -> Any:
        try:
            data = self._load()
        except (OSError, ValueError):
            if strict:
                raise
            return None
        value = data.get(key)
        legacy = self._legacy_key(key)
        if value is None and legacy is not None:
            value = data.get(legacy)
        return value

    def get(self, key: str) -> Any:
        value = self.record(key)
        if isinstance(value, dict):
            return value.get("tmp_id")
        return value

    def get_tmp_id(self, key: str) -> str | None:
        value = self.get(key)
        return str(value) if value else None

    def bind(self, key: str, tmp_id: str, player_name: str) -> bool:
        with self._lock:
            try:
                data = self._load()
            except (OSError, ValueError):
                return False
            data[key] = {"tmp_id": str(tmp_id), "player_name": player_name, "bind_time": time.time()}
            return self._save(data)

    def unbind(self, key: str) -> bool:
        with self._lock:
            try:
                data = self._load()
            except (OSError, ValueError):
                return False
            removed = data.pop(key, None) is not None
            legacy = self._legacy_key(key)
            if legacy is not None:
                removed = data.pop(legacy, None) is not None or removed
            return self._save(data) if removed else False
