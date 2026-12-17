"""List only authorized references and project summaries after page selection."""

import json
import re
from hashlib import sha256

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from evaluation.audit import Action
from evaluation.policy import Actor, Document, authorize, restricted
from evaluation.store import LIMITS, Store
from evaluation.validation import Refusal, identifier

SUMMARY_FIELDS = (
    "kind",
    "name",
    "updatedAt",
    "nextExpiryAt",
    "expiredCases",
    "pinnable",
    "reasonCode",
    "deletedAt",
    "counts",
)


def page(request: Request, references: list[Document], counts: dict[str, int]) -> Document:
    query = request.query_params
    if set(query) - {"limit", "cursor"} or len(query.multi_items()) != len(query):
        raise Refusal("invalid_text")
    raw = query.get("limit", "100")
    if not re.fullmatch(r"[1-9][0-9]?|100", raw):
        raise Refusal("invalid_text", "limit")
    limit = int(raw)
    # A change to the visible sequence invalidates offsets rather than skipping an item.
    scope = [request.state.actor.subject, request.url.path, limit, references]
    digest = sha256(json.dumps(scope, sort_keys=True).encode()).digest()

    def cursor(offset: int) -> str:
        return sha256(digest + str(offset).encode()).hexdigest()

    start = 0
    if "cursor" in query:
        for start in range(limit, len(references), limit):
            if cursor(start) == query["cursor"]:
                break
        else:
            raise Refusal("invalid_text", "cursor")
    end = start + limit
    return {
        "items": references[start:end],
        "nextCursor": cursor(end) if end < len(references) else None,
        "total": len(references),
        "counts": counts,
    }


async def own_drafts(store: Store, actor: Actor) -> list[Document]:
    result = []
    async for draft in store.control.scan(store.partition, "draft:"):
        if draft.get("closed") or draft.get("owner") != actor.subject:
            continue
        try:
            await store._eligible_entries(draft)
            base = await store._base(draft)
        except Refusal as error:
            if error.status not in (403, 404, 409):
                raise
            continue
        await store._fence({draft["id"]: draft, **{k: v for k, (_, v) in base.items()}})
        result.append({"draftId": draft["draftId"], "etag": draft["etag"]})
    return sorted(result, key=lambda item: item["draftId"])


async def history(store: Store, actor: Actor, kind: str, asset: str) -> list[Document]:
    key = f"head:{kind}:{asset}"
    head = await store._get(key)
    authorize(store.settings, actor, "read", real=restricted(head))
    result = []
    for number in range(head["counter"], 0, -1):
        version = f"v{number}"
        pointer = await store._get(f"pin:{kind}:{asset}:{version}")
        try:
            await store._eligible_entries(pointer)
        except Refusal as error:
            if error.status != 403:
                raise
            continue
        result.append({"id": asset, "version": version})
    await store._fence({key: head})
    return result


def routes(store: Store) -> APIRouter:
    router = APIRouter(prefix="/v1")

    @router.get("/counts")
    async def counts(request: Request) -> JSONResponse:
        request.state.action = Action.READ
        request.state.kind = "counts"
        if request.query_params:
            raise Refusal("invalid_text")
        return JSONResponse(await store.visible_counts(request.state.actor))

    @router.get("/drafts")
    async def drafts(request: Request) -> JSONResponse:
        request.state.action = Action.READ
        request.state.kind = "drafts"
        actor = request.state.actor
        authorize(store.settings, actor, "draft", owner=actor.subject)
        refs = await own_drafts(store, actor)
        return JSONResponse(page(request, refs, await store.visible_counts(actor)))

    @router.get("/{kind}")
    @router.get("/{kind}/{id}/versions")
    async def assets(request: Request, kind: str) -> JSONResponse:
        if kind not in LIMITS:
            raise Refusal("not_found", status=404)
        request.state.action = Action.READ
        request.state.kind = kind
        actor = request.state.actor
        authorize(store.settings, actor, "read")
        if "id" in request.path_params:
            asset = identifier(request.path_params["id"], "id")
            request.state.entity = asset
            refs = await history(store, actor, kind, asset)
            totals = await store.visible_counts(actor)
        else:
            refs = []
            totals = dict.fromkeys(LIMITS, 0)
            async for resource, asset, version in store.visible_heads(actor):
                totals[resource] += 1
                if resource == kind:
                    refs.append({"id": asset, "version": version})
            refs.sort(key=lambda item: item["id"])
        result = page(request, refs, totals)
        for ref in result["items"]:
            snapshot = await store.snapshot(actor, kind, ref["id"], ref["version"])
            ref.update({key: snapshot[key] for key in SUMMARY_FIELDS if key in snapshot})
        return JSONResponse(result)

    return router
