DEFAULT_TMP_API_BASE_URL = "http://127.0.0.1:9100"
DEFAULT_MAP_BASE_URL = "http://127.0.0.1:8080"
DEFAULT_MAP_VERSION = "1.62"
DEFAULT_MAP_GAME = "ETS2"
DEFAULT_MAP_SOURCE = "TMP"
HTTP_TIMEOUT_SECONDS = 10

MAP_SOURCE_ORDER = {
    "ETS2": ("Europe", "TMP", "Europe_Promods", "TMP_Promods"),
    "ATS": ("American", "TMP", "American_Promods", "TMP_Promods"),
}
MAP_SOURCES = {game: frozenset(sources) for game, sources in MAP_SOURCE_ORDER.items()}
MAP_GAMES = tuple(MAP_SOURCE_ORDER)
