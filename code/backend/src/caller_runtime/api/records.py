"""Management-only conversation metadata reads. Never echo input or store failures."""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import datetime

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from caller_runtime.adapters.record_repository import RecordRepository
from caller_runtime.api.connection import WorkloadIdentity
from caller_runtime.observability import Telemetry
from caller_runtime.services.record_aggregates import aggregates
from caller_runtime.services.record_queries import (
    MAX_BYTES,
    InvalidQuery,
    Query,
    detail,
    identifier,
    live,
    page,
)

PATH = "/v1/conversation-records"
HEADERS = {"Cache-Control": "no-store"}
READ_SECONDS = 5
READ_REASONS = {200: "read", 400: "invalid", 401: "denied", 403: "denied", 404: "not_found"}


def _error(status: int, code: str) -> JSONResponse:
    return JSONResponse({"error": {"code": code}}, status_code=status, headers=HEADERS)


def _wanted(request: Request) -> tuple[bool, bool, bool, bool]:
    """Older clients reject unknown fields, so newer fields are sent only on request."""
    preferences = ",".join(request.headers.getlist("prefer")).split(",")
    wanted = {value.strip().lower() for value in preferences}
    return (
        "turn-latency" in wanted,
        "call-voice" in wanted,
        "linked-record" in wanted,
        "conversation-summary" in wanted,
    )


async def _disconnect(request: Request, budget: asyncio.Timeout) -> None:
    while (await request.receive())["type"] != "http.disconnect":
        pass
    budget.reschedule(0)


def create_router(
    *,
    workload_identity: WorkloadIdentity,
    repository: Callable[[], Awaitable[RecordRepository]] | None,
    utc_now: Callable[[], datetime],
    summaries: bool = False,
) -> APIRouter:
    router = APIRouter()
    capacity = asyncio.Semaphore(4)

    async def read(request: Request) -> JSONResponse:
        if request.url.scheme != "https":
            return _error(403, "forbidden")
        try:
            principal = await workload_identity.require_runtime(request)
        except Exception:
            return _error(401, "unauthorized")
        if not isinstance(principal, str) or not principal.strip() or len(principal) > 128:
            return _error(401, "unauthorized")

        params = request.query_params
        if len(params.multi_items()) != len(params):
            raise InvalidQuery
        key = request.path_params.get("id")
        route = request.scope["route"].name
        if key is not None or route == "record_live":
            if params:
                raise InvalidQuery
            if key is not None:
                identifier(key)
        else:
            query = Query.parse(params, aggregate=route == "record_aggregates")
        if repository is None:
            return _error(503, "records_off")
        if capacity.locked():
            return _error(503, "records_unavailable")
        async with capacity:
            store = await repository()
            latency, voice, linked, summary = _wanted(request)
            summary = summary and summaries
            if key is not None:
                result = await detail(
                    store,
                    key,
                    utc_now,
                    latency=latency,
                    voice=voice,
                    linked=linked,
                    summary=summary,
                )
                if result is None:
                    return _error(404, "record_not_found")
            elif route == "record_live":
                result = await live(store, utc_now)
            elif query.bucket is not None:
                result = await aggregates(store, query, utc_now, latency=latency)
            else:
                result = await page(
                    store, query, utc_now, latency=latency, voice=voice, summary=summary
                )
            response = JSONResponse(result.data, headers=HEADERS)
            if len(response.body) > MAX_BYTES:
                return _error(503, "records_unavailable")
            result.check_expiry(utc_now())
            return response

    @router.get(PATH + "/{id}")
    @router.get(PATH + "/live", name="record_live")
    @router.get(PATH + "/aggregates", name="record_aggregates")
    @router.get(PATH)
    async def records(request: Request) -> JSONResponse:
        loop = asyncio.get_running_loop()
        started = loop.time()
        deadline = started + READ_SECONDS
        try:
            async with asyncio.timeout_at(deadline) as budget:
                watcher = asyncio.create_task(_disconnect(request, budget))
                try:
                    response = await read(request)
                finally:
                    watcher.cancel()
                    await asyncio.gather(watcher, return_exceptions=True)
                if loop.time() >= deadline:
                    raise TimeoutError
        except InvalidQuery:
            response = _error(400, "invalid_request")
        except Exception:
            response = _error(503, "records_unavailable")
        telemetry = getattr(request.app.state, "telemetry", None)
        if repository is not None and isinstance(telemetry, Telemetry):
            telemetry.record_event(
                "read",
                READ_REASONS.get(response.status_code, "unavailable"),
                loop.time() - started,
                correlation_id=getattr(request.state, "correlation_id", None),
            )
        return response

    return router
