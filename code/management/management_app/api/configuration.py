"""Configuration API: `GET` and `PUT /v2/configuration`, for authenticated managers only.

`GET` returns the active revision with its ETag. `PUT` needs `If-Match` and a CSRF token, validates
the graph (including the secret scan) and publishes a new revision, or answers 409 on a stale ETag.
Bodies are capped and parsed with duplicate-key rejection. Errors are `application/problem+json`
with a fixed code and, for validation, issues that carry only a field path and rule id.
"""

import asyncio
import json
import re
from typing import Any, Protocol

from fastapi import APIRouter, HTTPException, Request
from starlette.responses import JSONResponse

from management_app.adapters.configuration_repository import (
    ConfigurationRejected,
    Document,
    Publication,
    graph_document,
    verified_revision,
)
from management_app.api.problems import problem_response, record_denial
from management_app.models.capabilities import console_servers, stamp_allowed
from management_app.models.configuration import (
    AGENT_ADDITIONS,
    AGENT_HANDOVER_FIELDS,
    AGENT_MODEL_FIELDS,
    BRAND_SETTINGS,
    HANDOVER_SETTINGS,
    INTRODUCTION_SETTINGS,
    MODALITY_SETTINGS,
    VOICE_SETTINGS,
)
from management_app.observability import sanitize_correlation_id
from management_app.services.audit import AuditRecord
from management_app.services.configuration_validation import (
    INTRODUCTION_UNCLEAR,
    SNAPSHOT_LIMIT,
    encoded,
)
from management_app.services.graph_view import unreachable
from management_app.services.issue_wording import QUALITY
from management_app.services.notifications import Sender, send_published
from management_app.services.secret_detection import Issue

ETAG = re.compile(r'^"[A-Za-z0-9_-]{1,128}"$')
# Sent by the Settings page after the user confirmed a platform rules or voice instructions change.
CONFIRMATION_HEADER = "X-Caller-Confirm-Platform-Rules"
ERROR_CODES = {
    401: "authentication_required",
    403: "permission_denied",
    409: "configuration_conflict",
    413: "configuration_too_large",
    422: "invalid_configuration",
    428: "precondition_required",
    503: "configuration_unavailable",
    504: "configuration_deadline_exceeded",
}


class IdentityPort(Protocol):
    async def require_manager(self, request: Request) -> str: ...

    async def require_reader(self, request: Request, *, reader_role: str | None) -> str: ...


class ValidationPort(Protocol):
    def validate(
        self,
        payload: Document,
        *,
        previous_revision: Document | None = None,
        publishing: bool = False,
    ) -> list[Issue]: ...

    def confirmation_issues(self, payload: Document, previous: Document | None) -> list[Issue]: ...


class RepositoryPort(Protocol):
    async def read_active(self) -> Publication | None: ...

    async def publish(
        self, payload: Document, *, if_match: str, actor_id: str, actor_name: str = ""
    ) -> Publication | None: ...


class AuditPort(Protocol):
    async def recover_publication(self, committed_revision: Document) -> bool: ...

    async def record(self, record: AuditRecord) -> bool: ...


def problem(status: int, correlation: str, issues: list[Issue] | None = None) -> JSONResponse:
    safe = [
        {
            "path": issue["path"],
            "code": issue["code"],
            "rule_id": issue["rule_id"],
            "policy_version": issue["policy_version"],
        }
        | ({"name": issue["name"]} if "name" in issue else {})
        for issue in (issues or [])[:64]
    ]
    allowed = {
        "credential_literal_prohibited",
        "secret_reference_invalid",
        "secret_reference_unknown",
        "invalid_configuration",
        "configuration_too_large",
        "publication_too_large",
        "configuration_text_too_large",
        "platform_rules_unconfirmed",
        "community_description_required",
        INTRODUCTION_UNCLEAR,
        "approval_required",
        "file_damaged",
        "file_newer",
        *QUALITY,
    }
    code = next((item["code"] for item in safe if item["code"] in allowed), ERROR_CODES[status])
    return problem_response(status, correlation, code, safe)


def unique_object(pairs: list[tuple[str, Any]]) -> Document:
    document: Document = {}
    for key, value in pairs:
        if key in document:
            raise ValueError("duplicate_json_property")
        document[key] = value
    return document


def publication_condition(request: Request) -> str:
    values = request.headers.getlist("if-match")
    if not values:
        raise HTTPException(428, "precondition_required")
    if len(values) != 1 or not ETAG.fullmatch(values[0]):
        raise HTTPException(422, "invalid_configuration_condition")
    return values[0]


async def read_graph(request: Request, limit: int = SNAPSHOT_LIMIT) -> Document:
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > limit:
            raise HTTPException(413, "configuration_too_large")
    try:
        document = json.loads(body, object_pairs_hook=unique_object)
        if not isinstance(document, dict):
            raise ValueError("graph_object_required")
        encoded(document)
        return document
    except ValueError, TypeError, RecursionError:
        raise HTTPException(422, "invalid_configuration") from None


def revision_response(
    publication: Publication,
    correlation: str,
    *,
    editor: bool = True,
) -> JSONResponse:
    snapshot, etag = publication
    if not ETAG.fullmatch(etag):
        raise ValueError("invalid_storage_etag")
    revision = verified_revision(snapshot)
    if not editor:
        revision.pop("publication", None)
        # Tester-only users never receive the modality texts (FR-036) or the later fields.
        settings = revision.get("conversationSettings")
        if isinstance(settings, dict):
            for key in (
                *MODALITY_SETTINGS,
                *HANDOVER_SETTINGS,
                *INTRODUCTION_SETTINGS,
                *VOICE_SETTINGS,
                *BRAND_SETTINGS,
            ):
                settings.pop(key, None)
        for agent in revision.get("agents", []):
            for key in AGENT_ADDITIONS + AGENT_HANDOVER_FIELDS + AGENT_MODEL_FIELDS:
                agent.pop(key, None)
        # Nor anything about the servers that editors added.
        added = {row["connectionId"] for row in revision["mcpConnections"] if "address" in row}
        tools = {row["toolId"] for row in revision["tools"] if row["mcpConnectionId"] in added}
        for holder, key, field, hidden in (
            (revision, "mcpConnections", "connectionId", added),
            (revision, "tools", "toolId", tools),
            *((agent, "capabilityAssignments", "toolId", tools) for agent in revision["agents"]),
        ):
            holder[key] = [row for row in holder[key] if row[field] not in hidden]
    # Advisory only: an unreachable community never blocks publication.
    revision["warnings"] = [
        {"code": "community_unreachable", "communityId": identifier}
        for identifier in unreachable(revision)
    ]
    return JSONResponse(
        revision,
        headers={"ETag": etag, "Cache-Control": "no-store", "X-Correlation-ID": correlation},
    )


def create_router(
    *,
    repository: RepositoryPort,
    identity: IdentityPort,
    validator: ValidationPort,
    audit: AuditPort,
    reader_role: str | None = None,
    notifications: Sender | None = None,
) -> APIRouter:
    if any(port is None for port in (repository, identity, validator, audit)):
        raise ValueError("configuration_ports_required")
    router = APIRouter()

    @router.get("/v2/configuration")
    async def read(request: Request) -> JSONResponse:
        deadline = asyncio.get_running_loop().time() + 10
        correlation = sanitize_correlation_id(request.headers.get("X-Correlation-ID"))
        actor = None
        try:
            async with asyncio.timeout_at(deadline):
                editor = True
                try:
                    actor = await identity.require_manager(request)
                except HTTPException:
                    if reader_role is None:
                        raise
                    actor = await identity.require_reader(request, reader_role=reader_role)
                    editor = False
                if request.query_params:
                    raise HTTPException(422, "unsupported_configuration_parameters")
                current = await repository.read_active()
                # What is published stays readable when the catalog no longer has its voices.
                if current is None or validator.validate(
                    graph_document(current[0]), previous_revision=current[0]
                ):
                    raise ValueError("configuration_unavailable")
                return revision_response(current, correlation, editor=editor)
        except HTTPException as error:
            if error.status_code in (401, 403):
                await record_denial(audit, correlation, actor, deadline)
            return problem(
                error.status_code if error.status_code in ERROR_CODES else 503, correlation
            )
        except TimeoutError:
            return problem(504, correlation)
        except Exception:
            return problem(503, correlation)

    @router.put("/v2/configuration")
    async def write(request: Request) -> JSONResponse:
        deadline = asyncio.get_running_loop().time() + 10
        correlation = sanitize_correlation_id(request.headers.get("X-Correlation-ID"))
        actor = None
        try:
            async with asyncio.timeout_at(deadline):
                actor = await identity.require_manager(request)
                if request.query_params:
                    raise HTTPException(422, "unsupported_configuration_parameters")
                if_match = publication_condition(request)
                payload = await read_graph(request)
                servers = bool(console_servers(payload))
                issues = [] if servers else validator.validate(payload, publishing=True)
                voices = any(issue["rule_id"] == "conversation_voice" for issue in issues)
                confirmed = request.headers.get(CONFIRMATION_HEADER) == "confirmed"
                previous = None
                if servers or voices or not (issues or confirmed):
                    current = await repository.read_active()
                    previous = current[0] if current is not None else None
                if servers or voices:
                    # Voices and servers that are already published stay valid.
                    stamp_allowed(payload, (previous,), actor)
                    issues = validator.validate(
                        payload, previous_revision=previous, publishing=True
                    )
                if issues:
                    raise ConfigurationRejected(issues)
                # Platform rules and voice instructions change only with the Settings page's
                # explicit confirmation (FR-030, FR-037).
                if not confirmed:
                    unconfirmed = validator.confirmation_issues(payload, previous)
                    if unconfirmed:
                        raise ConfigurationRejected(unconfirmed)
                name = getattr(identity, "display_name", lambda _request: "")(request)
                published = await repository.publish(
                    payload, if_match=if_match, actor_id=actor, actor_name=name
                )
                if published is None:
                    raise HTTPException(409, "configuration_conflict")
                response = revision_response(published, correlation)
        except ConfigurationRejected as error:
            status = (
                413
                if any(
                    issue["code"] in {"configuration_too_large", "publication_too_large"}
                    for issue in error.issues
                )
                else 422
            )
            return problem(status, correlation, error.issues)
        except HTTPException as error:
            if error.status_code in (401, 403):
                await record_denial(audit, correlation, actor, deadline)
            return problem(
                error.status_code if error.status_code in ERROR_CODES else 503, correlation
            )
        except TimeoutError:
            return problem(504, correlation)
        except Exception:
            return problem(503, correlation)
        send_published(notifications, published[0], name)
        try:
            async with asyncio.timeout_at(min(deadline, asyncio.get_running_loop().time() + 2)):
                await audit.recover_publication(published[0])
            response.headers["X-Audit-Status"] = "recorded"
        except Exception:
            response.headers["X-Audit-Status"] = "pending"
        return response

    return router
