"""Private commands for the disposable editor host: the owner's, and an approver's decision."""

import asyncio

from fastapi import APIRouter, HTTPException, Request
from starlette.responses import JSONResponse

from management_app.adapters.configuration_repository import (
    DraftCapacityExceeded,
    DraftConflict,
)
from management_app.api.configuration import (
    CONFIRMATION_HEADER,
    ERROR_CODES,
    problem,
    publication_condition,
    read_graph,
)
from management_app.observability import draft_alert, sanitize_correlation_id
from management_app.services.configuration_publication import ConfigurationRejected
from management_app.services.configuration_validation import SNAPSHOT_LIMIT
from management_app.services.drafts import PUBLISH, DraftService

# A file of 2 MB as a JSON string.
IMPORT_LIMIT = 6 * 1024 * 1024
SHOWN = ("draftId", "version")


def shown_draft(request: Request) -> tuple[str, str] | None:
    """The ID and version of the draft that the page shows, both or neither."""
    fields = request.query_params.multi_items()
    if not fields:
        return None
    if sorted(name for name, _value in fields) != sorted(SHOWN):
        raise ValueError("invalid_shown_draft")
    values = dict(fields)
    return values["draftId"], values["version"]


def create_router(service: DraftService) -> APIRouter:
    router = APIRouter()

    @router.get("/draft/v1")
    @router.get("/draft/v1/review")
    @router.get("/draft/v1/export")
    @router.put("/draft/v1")
    @router.put("/draft/v1/import")
    @router.put("/draft/v1/drafts/{draft_id}/decision")
    async def draft(request: Request) -> JSONResponse:
        correlation = sanitize_correlation_id(request.headers.get("X-Correlation-ID"))
        try:
            async with asyncio.timeout(10):
                review = request.url.path.endswith("/review")
                export = request.url.path.endswith("/export")
                imported = request.url.path.endswith("/import")
                scope = service.access.require(
                    request,
                    parameters=frozenset(SHOWN if review else ("revision",) if export else ()),
                )
                limit = IMPORT_LIMIT if imported else SNAPSHOT_LIMIT
                command = await read_graph(request, limit) if request.method == "PUT" else None
                draft_id = request.path_params.get("draft_id")
                if draft_id is not None:
                    body, pending = await service.decide(scope, draft_id, command or {})
                elif export:
                    (revision,) = request.query_params.getlist("revision")
                    body, pending = await service.export(scope, revision, correlation), False
                elif review:
                    body, pending = await service.review(scope, shown_draft(request)), False
                elif imported:
                    body, pending = await service.import_file(scope, command or {})
                elif command is not None and command.get("action") == "request-review":
                    body, pending = await service.request_review(scope, command)
                elif command is not None and command.get("action") == "publish":
                    if command.keys() - {"note"} != PUBLISH:
                        raise ValueError("invalid_command")
                    body, pending = await service.publish(
                        scope,
                        command,
                        if_match=publication_condition(request),
                        confirmed=request.headers.getlist(CONFIRMATION_HEADER) == ["confirmed"],
                    )
                else:
                    body, pending = await service.execute(scope, command)
                headers = {"X-Correlation-ID": correlation}
                if "liveEtag" in body:
                    headers["ETag"] = body["liveEtag"]
                if pending or "publishedRevision" in body:
                    headers["X-Audit-Status"] = "pending" if pending else "recorded"
                response = JSONResponse(body, headers=headers)
        except HTTPException as error:
            if error.status_code in (401, 403):
                draft_alert("denied")
            response = problem(
                error.status_code if error.status_code in ERROR_CODES else 503, correlation
            )
        except DraftCapacityExceeded:
            draft_alert("overload", correlation)
            response = problem(503, correlation)
        except DraftConflict:
            response = problem(409, correlation)
        except ConfigurationRejected as rejected:
            large = {"configuration_too_large", "publication_too_large"}
            status = 413 if any(i["code"] in large for i in rejected.issues) else 422
            response = problem(status, correlation, rejected.issues)
        except ValueError:
            response = problem(422, correlation)
        except TimeoutError:
            response = problem(504, correlation)
        except Exception:
            response = problem(503, correlation)
        response.headers["Cache-Control"] = "private, no-store"
        return response

    return router
