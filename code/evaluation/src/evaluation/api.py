"""Compose the private evaluation service with explicit dependencies and safe probes."""

import asyncio
import re
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from starlette.middleware.base import RequestResponseEndpoint

from evaluation import assets, cases, drafts
from evaluation.audit import Action, Documents, Sink
from evaluation.datasets import Catalogue
from evaluation.maintenance import Maintenance, Processor
from evaluation.media import MAX_WAV, Blob
from evaluation.observability import Telemetry, correlation_id
from evaluation.policy import Clock, Verifier
from evaluation.settings import Settings
from evaluation.store import Store
from evaluation.validation import Refusal, read_body

type Probes = Mapping[str, Callable[[], Awaitable[bool]]]


def utc_now() -> datetime:
    return datetime.now(UTC)


def create_app(
    settings: Settings,
    control: Documents,
    records: Documents,
    audit: Sink,
    now: Clock = utc_now,
    *,
    probes: Probes | None = None,
    telemetry: Telemetry | None = None,
    blob: Blob | None = None,
    catalogue: Catalogue | None = None,
    processor: Processor | None = None,
) -> FastAPI:
    verifier = Verifier(settings, control, now)
    monitor = telemetry or Telemetry(settings.environment)
    store = Store(settings, control, records, audit, now, monitor, blob=blob, catalogue=catalogue)
    maintenance = Maintenance(store, processor)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        async with maintenance.running():
            yield

    app = FastAPI(
        openapi_url=None, docs_url=None, redoc_url=None, redirect_slashes=False, lifespan=lifespan
    )
    journal = store.journal
    checks = dict(probes or {})

    @app.middleware("http")
    async def boundary(request: Request, call_next: RequestResponseEndpoint) -> Response:
        correlation = correlation_id(request.headers.get("x-correlation-id"))
        request.state.correlation = correlation
        request.state.action = Action.REQUEST
        request.state.kind = "request"
        request.state.entity = ""
        request.state.version = ""
        subject = "anonymous"
        unavailable = Refusal("dependency_unavailable", status=503)
        with monitor.request(correlation) as span:
            try:
                if request.url.path in {"/healthz", "/readyz"}:
                    response = await call_next(request)
                else:
                    path = request.url.path
                    audio = request.method == "PUT" and bool(
                        re.fullmatch(r"/v1/drafts/[^/]+/cases/[^/]+/audio", path)
                    )
                    maximum = 2_000_000
                    if path.startswith("/v1/datasets") or "/cases/" in path:
                        maximum = 4_000_000
                    raw = await read_body(request, MAX_WAV if audio else maximum, audio=audio)
                    target = request.scope["raw_path"].decode("ascii")
                    if request.scope["query_string"]:
                        target += "?" + request.scope["query_string"].decode("ascii")
                    headers = request.headers.getlist("authorization")
                    if len(headers) != 1 or not headers[0].startswith("Bearer "):
                        raise Refusal("authentication_required", status=401)
                    actor = await verifier.verify(headers[0][7:], request.method, target, raw)
                    subject = actor.subject
                    if actor.caller_origin and (
                        request.method != "POST" or target not in {"/v1/callers", "/v1/drafts"}
                    ):
                        raise Refusal("authentication_required", status=401)
                    request.state.actor = actor
                    request.state.body = raw
                    request.state.target = target
                    response = await call_next(request)
                    if (
                        request.method != "GET"
                        and response.status_code < 300
                        and request.state.kind in {"datasets", "drafts"}
                    ):
                        maintenance.wake()
                    if response.status_code in {404, 405}:
                        raise Refusal("not_found", status=404)
                    if request.method == "GET":
                        await journal.record(
                            "audit:" + uuid4().hex,
                            journal.intent(
                                subject,
                                correlation,
                                Action.READ,
                                request.state.kind,
                                request.state.entity,
                                request.state.version,
                            ),
                        )
                        if (due := getattr(request.state, "deadline", None)) and now() >= due:
                            response = Refusal("case_expired", status=410).response(correlation)
            except Refusal as error:
                try:
                    await journal.record(
                        "audit:" + uuid4().hex,
                        journal.intent(
                            subject,
                            correlation,
                            request.state.action,
                            request.state.kind,
                            request.state.entity,
                            request.state.version,
                            denied=True,
                        ),
                    )
                    response = error.response(correlation)
                except Exception:
                    monitor.failure("audit")
                    response = unavailable.response(correlation)
            except Exception:
                monitor.failure("store")
                response = unavailable.response(correlation)
            monitor.finish(span, correlation, response.status_code)
        response.headers["X-Correlation-ID"] = correlation
        response.headers["Cache-Control"] = "no-store"
        return response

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

    app.include_router(cases.routes(store))
    app.include_router(drafts.routes(store))
    app.include_router(assets.routes(store))
    return app
