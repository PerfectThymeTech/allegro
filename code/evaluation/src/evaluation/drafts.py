"""Owner-only service drafts; no private revision is a published version."""

from typing import Literal, NotRequired, TypedDict

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import TypeAdapter

from evaluation.assets import (
    ETag,
    body_of,
    if_match,
    mutation,
    save_draft,
    validate_asset,
)
from evaluation.audit import Action
from evaluation.policy import Document, authorize
from evaluation.store import Store
from evaluation.validation import Id, Refusal, identifier, validate


class DraftInput(TypedDict):
    kind: Literal["callers", "datasets", "judges"]
    changes: Document
    assetId: NotRequired[Id]
    baseEtag: NotRequired[ETag]


INPUT = TypeAdapter(DraftInput)


def routes(store: Store) -> APIRouter:
    router = APIRouter(prefix="/v1/drafts")

    def identify(request: Request, draft_id: str = "") -> None:
        request.state.kind = "drafts"
        request.state.entity = identifier(draft_id, "draftId") if draft_id else ""
        request.state.action = Action.READ if request.method == "GET" else Action.DRAFT
        actor = request.state.actor
        authorize(store.settings, actor, "draft", owner=actor.subject)

    @router.post("")
    async def create(request: Request) -> JSONResponse:
        identify(request)
        op = mutation(request, Action.DRAFT)
        body = body_of(request)
        validate(INPUT, body)
        if ("assetId" in body) != ("baseEtag" in body):
            raise Refusal("invalid_text", "baseEtag")
        validate_asset(body["kind"], body["changes"], partial=True)
        result = await store.create_draft(
            op, body["kind"], body["changes"], body.get("assetId"), body.get("baseEtag")
        )
        return JSONResponse(
            result,
            status_code=201,
            headers={
                "Location": "/v1/drafts/" + result["draftId"],
                "ETag": result["etag"],
            },
        )

    @router.get("/{draftId}")
    async def read(request: Request, draftId: str) -> JSONResponse:
        identify(request, draftId)
        draft = await store.draft(request.state.actor, draftId)
        request.state.deadline = draft.pop("_deadline", None)
        request.state.version = draft.get("baseVersion", "")
        return JSONResponse(draft, headers={"ETag": draft["etag"]})

    @router.put("/{draftId}")
    async def replace(request: Request, draftId: str) -> Response:
        identify(request, draftId)
        op = mutation(request, Action.DRAFT)
        etag = if_match(request)
        result = await store.replay(op)
        if result is None:
            draft = await store.draft(op.actor, draftId, include_staging=False)
            changes = body_of(request)
            validate_asset(draft["kind"], changes, partial=True)
            result = await store.update_draft(op, draftId, changes, etag)
        return Response(status_code=204, headers={"ETag": result["etag"]})

    @router.delete("/{draftId}")
    async def discard(request: Request, draftId: str) -> Response:
        identify(request, draftId)
        op = mutation(request, Action.DISCARD)
        done = await store.discard(op, draftId, if_match(request))
        return Response(status_code=204 if done else 202)

    @router.post("/{draftId}/save")
    async def save(request: Request, draftId: str) -> JSONResponse:
        identify(request, draftId)
        op = mutation(request, Action.VERSION)
        if request.state.body:
            raise Refusal("invalid_text")
        return await save_draft(store, op, draftId, if_match(request))

    return router
