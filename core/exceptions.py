class PluginError(Exception):
    pass


class ConfigurationError(PluginError, ValueError):
    pass


class LifecycleError(PluginError):
    pass


class HttpError(PluginError):
    pass


class HttpTimeoutError(HttpError):
    pass


class HttpConnectionError(HttpError):
    pass


class ResponseTooLargeError(HttpError, ValueError):
    pass


class ResponseFormatError(HttpError):
    pass


class HttpStatusError(HttpError):
    def __init__(self, status: int, path: str, retry_after: float | None = None, body: bytes = b""):
        self.status = status
        self.path = path
        self.retry_after = retry_after
        self.body = body
        super().__init__(f"HTTP {status}: {path}")

    @property
    def retryable(self) -> bool:
        return self.status == 429 or self.status >= 500


class TmpApiBusinessError(PluginError):
    def __init__(self, code: int, message: str):
        self.code = code
        self.message = message
        super().__init__(f"接口 {code}: {message}")


class PlayerNotFoundError(TmpApiBusinessError):
    pass


class VtcNotFoundError(TmpApiBusinessError):
    pass


class TranslationServiceError(TmpApiBusinessError):
    pass


class ServerNotFoundError(TmpApiBusinessError):
    pass


class PlayerOfflineError(PluginError):
    pass


class UnsupportedFeatureError(PluginError):
    def __init__(self, feature: str, reason: str):
        self.feature = feature
        self.reason = reason
        super().__init__(f"{feature}暂不可用：{reason}")


class MapError(PluginError):
    pass


class MapNotFoundError(MapError):
    pass


class MapSourceNotFoundError(MapError):
    pass


class MapMetadataError(MapError):
    pass


class MapCoordinateError(MapError, ValueError):
    pass
