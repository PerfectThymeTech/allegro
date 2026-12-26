"""The shared `application/problem+json` error response and denial audit of the management APIs.

Every API names its own fixed error codes; this builds the one response shape (no-store, correlation
id, `WWW-Authenticate` on 401) so no response can leak detail beyond status, code and correlation.
"""

import asyncio
from datetime import UTC, datetime
from http import HTTPStatus
from typing import Any, Protocol
from uuid import uuid4

from starlette.responses import JSONResponse

from management_app.services.audit import AuditRecord


class DenialAudit(Protocol):
    async def record(self, record: AuditRecord) -> bool: ...


async def record_denial(
    audit: DenialAudit, correlation: str, actor: str | None, deadline: float
) -> None:
    """Record a refused request; a failing audit store never changes the response."""
    try:
        record = AuditRecord(
            id="audit-" + uuid4().hex,
            timestamp=datetime.now(UTC),
            action="authorization.check",
            outcome="denied",
            actor_ref=actor or "anonymous",
            revision_id=None,
            correlation_id=correlation,
            reason_code="permission_denied",
        )
        async with asyncio.timeout_at(min(deadline, asyncio.get_running_loop().time() + 2)):
            await audit.record(record)
    except Exception:
        return


def problem_response(
    status: int,
    correlation: str,
    code: str,
    errors: list[dict[str, Any]] | None = None,
) -> JSONResponse:
    body: dict[str, Any] = {
        "type": "about:blank",
        "title": HTTPStatus(status).phrase,
        "status": status,
        "code": code,
        "correlation_id": correlation,
    }
    if errors:
        body["errors"] = errors
    headers = {"Cache-Control": "no-store", "X-Correlation-ID": correlation}
    if status == 401:
        headers["WWW-Authenticate"] = "Bearer"
    return JSONResponse(
        body, status_code=status, headers=headers, media_type="application/problem+json"
    )
