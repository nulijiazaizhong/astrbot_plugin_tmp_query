import math


def heading_to_direction(heading: float) -> str | None:
    if not math.isfinite(heading):
        return None
    normalized = ((heading % 360) + 360) % 360
    directions = [
        ("↑", "北"),
        ("↗", "东北"),
        ("→", "东"),
        ("↘", "东南"),
        ("↓", "南"),
        ("↙", "西南"),
        ("←", "西"),
        ("↖", "西北"),
    ]
    arrow, text = directions[int((normalized + 22.5) % 360 / 45)]
    return f"{arrow} {text}"
