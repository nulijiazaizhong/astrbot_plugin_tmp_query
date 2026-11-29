from __future__ import annotations

import re
from typing import Any

_SENSITIVE_QUERY = re.compile(
    r"(?i)((?:^|[?&\s])(?:key|token|secret|password|sign|signature|api_key|apikey|appid|auth)=)[^&\s]+"
)
_BEARER = re.compile(r"(?i)\b(Bearer\s+)[A-Za-z0-9._~+/=-]+")


def sanitize_for_log(message: Any) -> str:
    text = _SENSITIVE_QUERY.sub(r"\1***", str(message))
    return _BEARER.sub(r"\1***", text)


class PluginLogger:
    LEVELS = {"DEBUG": 10, "INFO": 20, "WARNING": 30, "ERROR": 40}

    def __init__(self, backend: Any, level: str = "INFO"):
        self.backend = backend
        self.threshold = self.LEVELS[level]

    def _log(self, level: str, message: Any, **kwargs: Any) -> None:
        if self.LEVELS[level] >= self.threshold:
            getattr(self.backend, level.lower())(sanitize_for_log(message), **kwargs)

    def debug(self, message: Any, **kwargs: Any) -> None:
        self._log("DEBUG", message, **kwargs)

    def info(self, message: Any, **kwargs: Any) -> None:
        self._log("INFO", message, **kwargs)

    def warning(self, message: Any, **kwargs: Any) -> None:
        self._log("WARNING", message, **kwargs)

    def error(self, message: Any, **kwargs: Any) -> None:
        self._log("ERROR", message, **kwargs)
