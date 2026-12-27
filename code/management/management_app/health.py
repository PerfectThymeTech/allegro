"""Management health API: `/healthz` liveness and `/readyz` readiness, mounted through Reflex.

Liveness never calls a dependency. Readiness reports 503 with one fixed reason
(`configuration_invalid` before startup finished, `dependency_unavailable` for a failed or slow
check) and the lifespan hook validates the mode and owns shutdown. Responses carry no dependency
detail, and the middleware records only approved route categories.
"""

import asyncio
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Protocol

from fastapi import FastAPI, Request
from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from management_app.metrics import CLIP_ROUTES, METHODS, RECORDING_ROUTES, ManagementMetrics
from management_app.observability import Telemetry, sanitize_correlation_id
from management_app.services.ports import LocalDependencies, ReadinessPort
from management_app.settings import Settings


class ManagementStartup(Protocol):
    async def require(self, settings: Settings) -> None: ...

    async def shutdown(self) -> None: ...


def create_health_api(
    settings: Settings,
    dependencies: ReadinessPort | None = None,
    *,
    metrics: ManagementMetrics | None = None,
) -> FastAPI:
    api = FastAPI(title="Allegro Management", docs_url=None, redoc_url=None)
    api.state.ready = False
    api.state.metrics = metrics
    dependency_port = (
        dependencies
        if dependencies is not None
        else LocalDependencies()
        if settings.mode == "local"
        else None
    )

    @api.get("/healthz")
    async def health() -> JSONResponse:
        return JSONResponse(
            {
                "status": "ok",
                "service": "management",
                "mode": settings.mode,
                "version": "0.1.0",
            }
        )

    @api.get("/readyz")
    async def readiness() -> JSONResponse:
        ready = api.state.ready
        reason = "configuration_invalid"
        if ready:
            reason = "dependency_unavailable"
            try:
                ready = dependency_port is not None and await asyncio.wait_for(
                    dependency_port.ready(),
                    timeout=0.25,
                )
            except Exception:
                ready = False
            if not ready and api.state.metrics is not None:
                api.state.metrics.dependency_failure("readiness", "unavailable")
        return JSONResponse(
            {
                "status": "ready" if ready else "not_ready",
                "service": "management",
                "mode": settings.mode,
                "version": "0.1.0",
                "capabilities": {
                    "live_calls": False,
                    "management_configuration": bool(
                        ready and getattr(api.state, "management_configuration", False)
                    ),
                },
                "reason_codes": [] if ready else [reason],
            },
            status_code=200 if ready else 503,
        )

    api.add_middleware(_Metadata, instance=settings.instance_id)
    return api


class _Metadata:
    """Pass ASGI sends straight through so playback deadlines cover the client write."""

    def __init__(self, app: ASGIApp, instance: str) -> None:
        self.app, self.instance = app, instance

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request = Request(scope)
        started = time.perf_counter()
        correlation = sanitize_correlation_id(request.headers.get("X-Correlation-ID"))
        path = request.url.path
        category = ManagementMetrics.route_for(path)
        route = path if path in {"/healthz", "/readyz"} else "unmatched"
        if category in RECORDING_ROUTES | CLIP_ROUTES:
            route = category
        telemetry: Telemetry = request.app.state.telemetry
        metrics: ManagementMetrics | None = request.app.state.metrics
        sent = False

        async def forward(message: Message) -> None:
            nonlocal sent
            if message["type"] == "http.response.start":
                sent = True
                if not path.startswith("/v1/recordings/"):
                    headers = MutableHeaders(scope=message)
                    headers["X-Correlation-ID"] = correlation
                    headers["X-Caller-Instance"] = self.instance
                telemetry.event(
                    "request",
                    "failure" if message["status"] >= 500 else "success",
                    correlation_id=correlation,
                )
                if metrics is not None:
                    metrics.request(
                        route=category,
                        method=request.method if request.method in METHODS else "OTHER",
                        status=message["status"],
                        seconds=min(3600, time.perf_counter() - started),
                    )
            await send(message)

        with telemetry.span("http.request", {"http.route": route}, headers=request.headers):
            try:
                await self.app(scope, receive, forward)
            except Exception:
                if sent:
                    raise
                response = JSONResponse({"error": "internal_error"}, status_code=500)
                await response(scope, receive, forward)


@asynccontextmanager
async def lifecycle(api: FastAPI, settings: Settings) -> AsyncIterator[None]:
    startup: ManagementStartup | None = getattr(api.state, "management_startup", None)
    try:
        if startup is None:
            settings.validate_startup()
        else:
            await startup.require(settings)
    except BaseException:
        try:
            if startup is not None:
                await startup.shutdown()
        finally:
            telemetry_on_failure: Telemetry | None = getattr(api.state, "telemetry", None)
            if telemetry_on_failure is not None:
                telemetry_on_failure.close()
            metrics_on_failure: ManagementMetrics | None = api.state.metrics
            if metrics_on_failure is not None:
                metrics_on_failure.close()
        raise
    telemetry: Telemetry = getattr(api.state, "telemetry", None) or Telemetry(
        "management", settings.mode
    )
    api.state.telemetry = telemetry
    metrics: ManagementMetrics = api.state.metrics or ManagementMetrics(mode=settings.mode)
    api.state.metrics = metrics
    try:
        api.state.ready = True
        telemetry.event("startup", "success")
        yield
    finally:
        api.state.ready = False
        telemetry.event("shutdown", "success")
        telemetry.close()
        metrics.close()
        api.state.metrics = None
        if startup is not None:
            await startup.shutdown()
