"""Compose the private evaluation service with explicit dependencies and safe probes."""

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from datetime import UTC, datetime

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from evaluation.policy import Clock, ConditionalWriter, Verifier
from evaluation.settings import Settings

type Probes = Mapping[str, Callable[[], Awaitable[bool]]]


def utc_now() -> datetime:
    return datetime.now(UTC)


def create_app(
    settings: Settings,
    control: ConditionalWriter,
    records: ConditionalWriter,
    audit: object,
    now: Clock = utc_now,
    *,
    probes: Probes | None = None,
) -> FastAPI:
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None, redirect_slashes=False)
    app.state.verifier = Verifier(settings, control, now)
    checks = dict(probes or {})

    @app.get("/healthz")
    async def health() -> JSONResponse:
        return JSONResponse({"status": "ok"}, headers={"Cache-Control": "no-store"})

    @app.get("/readyz")
    async def ready() -> JSONResponse:
        required = ("store", "audit", "blob")
        try:
            async with asyncio.timeout(2):
                dependencies = [checks[name] for name in required]
                results = await asyncio.gather(*(probe() for probe in dependencies))
                available = all(result is True for result in results)
        except Exception:
            available = False
        return JSONResponse(
            {"status": "ready" if available else "not_ready"},
            status_code=200 if available else 503,
            headers={"Cache-Control": "no-store"},
        )

    return app
