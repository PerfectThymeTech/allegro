"""Notifications API: `GET /v2/notifications` and `PUT /v2/notifications/read`.

Both work only for the signed-in person in the browser and return this person's list. They are
mounted only for the v2 shell with the storage enabled. Errors are `application/problem+json` with
a fixed code.
"""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import Field, StringConstraints, ValidationError
from starlette.responses import JSONResponse

from management_app.api.problems import DenialAudit, problem_response, record_denial
from management_app.models.capabilities import ConfigurationModel
from management_app.models.notifications import Role
from management_app.observability import sanitize_correlation_id
from management_app.security import IdentityService
from management_app.services.notifications import Notifications, Reader

BODY_LIMIT = 32_768
ERROR_CODES = {
    401: "authentication_required",
    403: "permission_denied",
    422: "invalid_notification_request",
    503: "notifications_unavailable",
}


class Marks(ConfigurationModel):
    ids: list[Annotated[str, StringConstraints(min_length=1, max_length=161)]] = Field(
        min_length=1, max_length=100
    )


async def _marks(request: Request) -> list[str]:
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > BODY_LIMIT:
            raise HTTPException(422)
    try:
        return Marks.model_validate_json(bytes(body)).ids
    except ValidationError:
        raise HTTPException(422) from None


def create_router(
    *,
    notifications: Notifications,
    identity: IdentityService,
    test_role: str | None,
    approver_role: str | None = None,
    audit: DenialAudit,
) -> APIRouter:
    router = APIRouter()

    def reader(request: Request, *, mutation: bool) -> Reader:
        if request.headers.get("authorization") is not None:
            raise HTTPException(401)
        principal = identity.browser_session(request, mutation=mutation).principal
        held: tuple[tuple[Role, str | None], ...] = (
            ("editor", identity.policy.manager_role),
            ("tester", test_role),
        )
        roles: tuple[Role, ...] = tuple(name for name, role in held if role in principal.roles)
        if not roles:
            raise HTTPException(403)
        # Only editors may read drafts, so the approver role has no effect without theirs.
        if "editor" in roles and approver_role in principal.roles:
            roles += ("approver",)
        if request.query_params:
            raise HTTPException(422)
        return Reader(principal.actor_id, roles)

    async def answer(
        request: Request, work: Callable[[], Awaitable[dict[str, Any]]]
    ) -> JSONResponse:
        deadline = asyncio.get_running_loop().time() + 10
        correlation = sanitize_correlation_id(request.headers.get("X-Correlation-ID"))
        try:
            async with asyncio.timeout_at(deadline):
                return JSONResponse(
                    await work(),
                    headers={"Cache-Control": "no-store", "X-Correlation-ID": correlation},
                )
        except HTTPException as error:
            status = error.status_code if error.status_code in ERROR_CODES else 503
            if status in (401, 403):
                await record_denial(audit, correlation, None, deadline)
        except Exception:
            status = 503
        return problem_response(status, correlation, ERROR_CODES[status])

    @router.get("/v2/notifications")
    async def listed(request: Request) -> JSONResponse:
        async def work() -> dict[str, Any]:
            return await notifications.page(reader(request, mutation=False))

        return await answer(request, work)

    @router.put("/v2/notifications/read")
    async def read(request: Request) -> JSONResponse:
        async def work() -> dict[str, Any]:
            person = reader(request, mutation=True)
            return await notifications.mark(person, await _marks(request))

        return await answer(request, work)

    return router
