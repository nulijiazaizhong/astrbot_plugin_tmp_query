from __future__ import annotations

import types
from dataclasses import MISSING, fields
from functools import cache
from typing import Any, Union, get_args, get_origin, get_type_hints

from ..core.exceptions import ResponseFormatError

_MISSING = object()
_model_hints = cache(get_type_hints)


def _convert(value: Any, annotation: Any) -> Any:
    if value is _MISSING:
        return value
    origin = get_origin(annotation)
    if origin in (Union, types.UnionType):
        if value is None and type(None) in get_args(annotation):
            return None
        for candidate in get_args(annotation):
            if candidate is type(None):
                continue
            try:
                return _convert(value, candidate)
            except ResponseFormatError:
                continue
        raise ResponseFormatError(f"值 {value!r} 不符合 {annotation}")

    if origin is list:
        if not isinstance(value, list):
            raise ResponseFormatError("期望 JSON 数组")
        item_type = get_args(annotation)[0]
        return [_convert(item, item_type) for item in value]
    if origin is tuple:
        if not isinstance(value, (list, tuple)):
            raise ResponseFormatError("期望 JSON 数组")
        args = get_args(annotation)
        if len(args) == 2 and args[1] is Ellipsis:
            return tuple(_convert(item, args[0]) for item in value)
        return tuple(_convert(item, item_type) for item, item_type in zip(value, args))
    if origin is dict:
        if not isinstance(value, dict):
            raise ResponseFormatError("期望 JSON 对象")
        args = get_args(annotation)
        return {key: _convert(item, args[1]) for key, item in value.items()}
    if isinstance(annotation, type) and hasattr(annotation, "from_dict"):
        return annotation.from_dict(value)
    if annotation is bool:
        if not isinstance(value, bool):
            raise ResponseFormatError("期望布尔值")
        return value
    if annotation is int:
        if not isinstance(value, int) or isinstance(value, bool):
            raise ResponseFormatError("期望整数")
        return value
    if annotation is float:
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise ResponseFormatError("期望数字")
        return float(value)
    if annotation is str:
        if not isinstance(value, str):
            raise ResponseFormatError("期望字符串")
        return value
    return value


def parse_model(model_type: Any, payload: Any) -> Any:
    if not isinstance(payload, dict):
        raise ResponseFormatError(f"{model_type.__name__} 需要 JSON 对象")
    hints = _model_hints(model_type)
    kwargs = {}
    for item in fields(model_type):
        head, *tail = item.name.split("_")
        default_alias = head + "".join(part.capitalize() for part in tail)
        alias = item.metadata.get("alias", default_alias)
        value = _convert(payload.get(alias, _MISSING), hints[item.name])
        if value is not _MISSING:
            kwargs[item.name] = value
        elif item.default is MISSING and item.default_factory is MISSING:
            raise ResponseFormatError(f"{model_type.__name__} 缺少字段 {alias}")
    return model_type(**kwargs)


def parse_models(model_type: Any, payload: Any) -> list[Any]:
    if not isinstance(payload, list):
        raise ResponseFormatError(f"{model_type.__name__} 列表需要 JSON 数组")
    return [parse_model(model_type, item) for item in payload]
