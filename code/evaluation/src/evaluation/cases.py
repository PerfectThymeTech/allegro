"""Owner-only staging and authorized access to an exact dataset publication."""

import re
from hashlib import sha256

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from evaluation.assets import body_of, if_match, mutation
from evaluation.audit import Action
from evaluation.datasets import deadline
from evaluation.manifests import member, summary
from evaluation.media import pcm
from evaluation.policy import authorize
from evaluation.retention import detail as case_detail
from evaluation.store import Store
from evaluation.validation import Refusal, identifier


def identify(request: Request, asset: str, version: str = "", case: str = "") -> None:
    request.state.action = Action.READ if request.method == "GET" else Action.DRAFT
    request.state.kind = "datasets" if version else "drafts"
    request.state.entity = identifier(asset, "id" if version else "draftId")
    if version and not re.fullmatch(r"v[1-9][0-9]*", version):
        raise Refusal("not_found", status=404)
    request.state.version = version
    if case:
        identifier(case, "caseId")
    if request.query_params and (case or not version):
        raise Refusal("invalid_text")


def routes(store: Store) -> APIRouter:
    router = APIRouter(prefix="/v1")
    draft = "/drafts/{draftId}/cases"
    shared = "/datasets/{id}/versions/{v}/cases"

    @router.post(draft)
    @router.put(draft + "/{caseId}")
    async def change(request: Request, draftId: str) -> Response:
        case = request.path_params.get("caseId")
        identify(request, draftId, case=case or "")
        op = mutation(request, Action.DRAFT)
        authorize(store.settings, op.actor, "draft", owner=op.actor.subject)
        etag = if_match(request)
        result = await store.change_case(op, draftId, etag, body_of(request), case)
        headers = {"ETag": result["etag"]}
        if case:
            return Response(status_code=204, headers=headers)
        headers["Location"] = f"/v1/drafts/{draftId}/cases/{result['caseId']}"
        return JSONResponse({"caseId": result["caseId"]}, status_code=201, headers=headers)

    @router.put(draft + "/{caseId}/audio")
    async def upload(request: Request, draftId: str, caseId: str) -> Response:
        identify(request, draftId, case=caseId)
        op = mutation(request, Action.DRAFT)
        authorize(store.settings, op.actor, "draft", owner=op.actor.subject)
        etag = if_match(request)
        if request.headers.get("content-type", "").lower() != "audio/wav":
            raise Refusal("invalid_audio", "audio")
        result = await store.change_case(op, draftId, etag, pcm(request.state.body), caseId)
        return Response(status_code=204, headers={"ETag": result["etag"]})

    @router.get(draft + "/{caseId}/audio")
    @router.get(shared + "/{caseId}/audio")
    async def audio(request: Request, caseId: str) -> Response:
        params = request.path_params
        asset = params.get("draftId") or params["id"]
        identify(request, asset, params.get("v", ""), caseId)
        async with store.case_read(request.state.actor, asset, params.get("v")) as (
            _,
            entries,
            real,
        ):
            entry = member(entries, caseId)

            def expired() -> bool:
                return real and "firstStoredAt" in entry and deadline(entry) <= store.now()

            if expired():
                raise Refusal("case_expired", status=410)
            if real and "firstStoredAt" in entry:
                request.state.deadline = deadline(entry)
            return await store.media.playback(entry, expired)

    @router.get(shared + "/{caseId}")
    async def detail(request: Request, id: str, v: str, caseId: str) -> JSONResponse:
        identify(request, id, v, caseId)
        async with store.case_read(request.state.actor, id, v) as (_, entries, real):
            entry = member(entries, caseId)
            result = await case_detail(store, caseId, entry, real)
            if real and result["status"] == "active":
                request.state.deadline = deadline(entry)
            return JSONResponse(result)

    @router.get(shared)
    async def page(request: Request, id: str, v: str) -> JSONResponse:
        identify(request, id, v)
        actor = request.state.actor
        async with store.case_read(actor, id, v) as (publication, entries, real):
            query = request.query_params
            if set(query) - {"limit", "cursor"} or len(query.multi_items()) != len(query):
                raise Refusal("invalid_text")
            raw = query.get("limit", "100")
            if not re.fullmatch(r"[1-9][0-9]?|100", raw):
                raise Refusal("invalid_text", "limit")
            limit = int(raw)

            def cursor(offset: int) -> str:
                return sha256(
                    f"{publication}:{actor.subject}:{limit}:{offset}".encode()
                ).hexdigest()

            start = 0
            if "cursor" in query:
                for start in range(limit, len(entries), limit):
                    if cursor(start) == query["cursor"]:
                        break
                else:
                    raise Refusal("invalid_text", "cursor")
            end = start + limit
            items = []
            for key in list(entries)[start:end]:
                item = summary(key, entries[key])
                if real and deadline(entries[key]) <= store.now():
                    item["status"] = "expired"
                items.append(item)
            return JSONResponse(
                {
                    "items": items,
                    "total": len(entries),
                    "nextCursor": cursor(end) if end < len(entries) else None,
                    "counts": await store.visible_counts(actor),
                }
            )

    return router
