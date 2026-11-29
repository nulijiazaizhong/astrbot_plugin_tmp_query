from __future__ import annotations

import asyncio
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Hashable
from typing import Any


class TTLCache:
    def __init__(self, max_entries: int = 64, default_ttl: float = 300, clock: Callable[[], float] = time.monotonic):
        if max_entries < 1 or default_ttl <= 0:
            raise ValueError("缓存容量和 TTL 必须大于 0")
        self.max_entries = max_entries
        self.default_ttl = default_ttl
        self.clock = clock
        self._values: OrderedDict[Hashable, tuple[float, Any]] = OrderedDict()
        self._locks: dict[Hashable, asyncio.Lock] = {}

    def get(self, key: Hashable) -> Any | None:
        item = self._values.get(key)
        if item is None:
            return None
        expires, value = item
        if expires <= self.clock():
            self._values.pop(key, None)
            return None
        self._values.move_to_end(key)
        return value

    def set(self, key: Hashable, value: Any, ttl: float | None = None) -> Any:
        lifetime = self.default_ttl if ttl is None else ttl
        if lifetime <= 0:
            raise ValueError("TTL 必须大于 0")
        self._values.pop(key, None)
        while len(self._values) >= self.max_entries:
            self._values.popitem(last=False)
        self._values[key] = (self.clock() + lifetime, value)
        return value

    async def get_or_load(self, key: Hashable, loader: Callable[[], Awaitable[Any]], ttl: float | None = None) -> Any:
        value = self.get(key)
        if value is not None:
            return value
        lock = self._locks.setdefault(key, asyncio.Lock())
        async with lock:
            value = self.get(key)
            if value is not None:
                return value
            loaded = await loader()
            return self.set(key, loaded, ttl)

    def clear(self) -> None:
        self._values.clear()
