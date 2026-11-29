from datetime import datetime, timedelta, timezone

BEIJING_TZ = timezone(timedelta(hours=8))


def parse_tmp_time(value: str | None) -> int:
    if not value:
        return 0
    try:
        text = value.strip()
        if text.endswith("Z") or (len(text) >= 6 and text[-6] in {"+", "-"}):
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        else:
            parsed = datetime.strptime(text, "%Y-%m-%d %H:%M:%S").replace(tzinfo=BEIJING_TZ)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=BEIJING_TZ)
        return int(parsed.astimezone(BEIJING_TZ).timestamp())
    except (TypeError, ValueError):
        return 0
