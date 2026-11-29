"""Shared coordinate normalization helpers."""

import math
from typing import Any


class MapMixin:
    @staticmethod
    def _finite_number(value: Any) -> float | None:
        if isinstance(value, bool):
            return None
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return number if math.isfinite(number) else None

    @classmethod
    def _read_map_coordinates(cls, item: Any) -> tuple[float, float] | None:
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            x, y = cls._finite_number(item[0]), cls._finite_number(item[1])
        elif isinstance(item, dict):

            def read_axis(*keys: str) -> float | None:
                for key in keys:
                    number = cls._finite_number(item.get(key))
                    if number is not None:
                        return number
                return None

            x = read_axis("axisX", "x", "X", "posX", "pos_x")
            y = read_axis("axisY", "y", "Y", "posY", "pos_y")
        else:
            return None
        return (x, y) if x is not None and y is not None else None
