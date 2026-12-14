"""Contract refusals contain only service-defined codes and field paths."""

import json
import math
import re
import unicodedata
from typing import Any, Never

from fastapi import Request
from fastapi.responses import JSONResponse


class Refusal(Exception):
    def __init__(self, code: str, path: str = "", status: int = 422) -> None:
        super().__init__(code)
        self.code = code
        self.path = path
        self.status = status

    def response(self, correlation: str) -> JSONResponse:
        return JSONResponse(
            {"code": self.code, "path": self.path, "correlationId": correlation},
            status_code=self.status,
        )


def text(value: object, path: str, *, name: bool = False, limit: int | None = None) -> str:
    if not isinstance(value, str) or not value.strip():
        raise Refusal("invalid_text", path)
    if any(unicodedata.category(c) in {"Cc", "Cs"} and (name or c not in "\n\t") for c in value):
        raise Refusal("invalid_text", path)
    if name:
        normalized = unicodedata.normalize("NFKC", value).strip()
        if normalized in {".", ".."} or re.search(r"[/\\∕⁄]|%(?:2e|2f|5c)", normalized, re.I):
            raise Refusal("invalid_text", path)
    if limit is not None and len(value.encode()) > limit:
        raise Refusal("limit_exceeded", path)
    return value


def identifier(value: object, path: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", value):
        raise Refusal("invalid_text", path)
    return value


def _invalid(_: str) -> Never:
    raise Refusal("invalid_text")


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise Refusal("invalid_text")
    return result


def _check_encoding(value: Any, depth: int = 0) -> None:
    if depth > 24:
        raise Refusal("limit_exceeded")
    if isinstance(value, str):
        value.encode()
    elif isinstance(value, float) and not math.isfinite(value):
        raise Refusal("invalid_text")
    elif isinstance(value, dict):
        for key, item in value.items():
            key.encode()
            _check_encoding(item, depth + 1)
    elif isinstance(value, list):
        for item in value:
            _check_encoding(item, depth + 1)


def decode(raw: bytes) -> dict[str, Any]:
    try:
        result = json.loads(raw.decode("utf-8"), object_pairs_hook=_object, parse_constant=_invalid)
        if not isinstance(result, dict):
            raise Refusal("invalid_text")
        _check_encoding(result)
        return result
    except ValueError, RecursionError:
        raise Refusal("invalid_text") from None


async def read_body(request: Request, maximum: int) -> bytes:
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > maximum:
            raise Refusal("limit_exceeded")
        data.extend(chunk)
    return bytes(data)
