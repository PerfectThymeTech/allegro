"""Common asset requests, immutable version reads and conditional publication."""

import re
from hashlib import sha256
from typing import Annotated, Any, Literal, NotRequired, TypedDict

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import Field, TypeAdapter

from evaluation.audit import Action
from evaluation.callers import validate_caller
from evaluation.policy import Document, authorize
from evaluation.store import LIMITS, Mutation, Store, conflict
from evaluation.validation import Id, Refusal, decode, identifier, text, validate

type ETag = Annotated[str, Field(pattern=r'^"[^"\s]+"$')]


class Model(TypedDict):
    deployment: Id
    version: str


class Judge(TypedDict):
    name: str
    type: Literal["llm", "code_check", "audio_check", "audio_judge", "human_rating"]
    scale: Literal["pass_fail", "one_to_five"]
    rubric: str
    model: NotRequired[Model]
    inputs: list[Literal["transcript", "trace", "case"]]
    scope: list[Literal["datasets", "callers"]]
    channels: list[Literal["voice", "text"]]
    gating: bool
    gateThreshold: Annotated[float, Field(ge=80, le=100)]
    unsureToHuman: bool


class Dataset(TypedDict):
    name: str
    source: Literal[
        "synthetic_speech", "recorded_calls", "simulated_callers", "chats", "human_ratings"
    ]
    classification: Literal["none", "synthetic", "real"]
    use: Literal["quality_gate", "exploratory", "judge_calibration"]
    cases: list[object]


class DraftReference(TypedDict):
    draftId: Id
    etag: ETag


SHAPES: dict[str, TypeAdapter[Any]] = {
    "judges": TypeAdapter(Judge),
    "datasets": TypeAdapter(Dataset),
}
REFERENCE = TypeAdapter(DraftReference)


def validate_asset(kind: str, body: Document, *, partial: bool = False) -> None:
    if kind == "callers":
        validate_caller(body, partial=partial)
        return
    if kind not in SHAPES:
        raise Refusal("invalid_text", "kind")
    validate(SHAPES[kind], body, partial=partial)
    for field, value in body.items():
        if isinstance(value, str):
            limit = 8192 if field == "rubric" else None
            text(value, field, name=field == "name", limit=limit)
        elif isinstance(value, dict):
            for key, child in value.items():
                text(child, f"{field}.{key}")
    for field in ("inputs", "scope", "channels"):
        if field in body and (not body[field] or len(set(body[field])) != len(body[field])):
            raise Refusal("invalid_text", field)
    if not partial and body.get("type") in {"llm", "audio_judge"} and "model" not in body:
        raise Refusal("invalid_text", "model")
    if len(body.get("cases", [])) > 2000:
        raise Refusal("limit_exceeded", "cases")


def body_of(request: Request) -> Document:
    if (
        request.headers.get("content-type", "").partition(";")[0].strip().lower()
        != "application/json"
    ):
        raise Refusal("invalid_text")
    return decode(request.state.body)


def mutation(request: Request, action: Action) -> Mutation:
    request.state.action = action
    keys = request.headers.getlist("idempotency-key")
    if len(keys) != 1:
        raise Refusal("invalid_text")
    key = identifier(keys[0], "")
    digest = sha256()
    for field in (request.method, request.state.target, request.headers.get("if-match", "")):
        digest.update(field.encode() + b"\0")
    if origin := request.state.actor.caller_origin:
        digest.update(origin.encode() + b"\0")
    digest.update(request.state.body)
    return Mutation(request.state.actor, key, digest.hexdigest(), request.state.correlation)


def if_match(request: Request) -> str:
    headers = request.headers.getlist("if-match")
    if not headers:
        raise Refusal("precondition_required", status=428)
    if len(headers) != 1 or not headers[0]:
        raise conflict()
    return headers[0]


def published(kind: str, result: Document) -> JSONResponse:
    asset, version = result["id"], result["version"]
    return JSONResponse(
        {"id": asset, "version": version},
        status_code=201,
        headers={"ETag": result["etag"], "Location": f"/v1/{kind}/{asset}/versions/{version}"},
    )


async def save_draft(
    store: Store,
    op: Mutation,
    draft_id: str,
    etag: str,
    *,
    target: tuple[str, str, str] | None = None,
) -> JSONResponse:
    if previous := await store.replay(op):
        return published(previous["kind"], previous)
    draft = await store.draft(op.actor, draft_id)
    kind = draft["kind"]
    base = draft.get("baseEtag")
    if draft["etag"] != etag or (target and target != (kind, draft["assetId"], base)):
        raise conflict()
    validate_asset(kind, draft["changes"])
    result = await store.publish(
        op,
        kind,
        draft["changes"],
        draft["assetId"] if base else None,
        base,
        {"draftId": draft_id, "etag": etag},
    )
    return published(kind, result)


def routes(store: Store) -> APIRouter:
    router = APIRouter(prefix="/v1")

    def identify(request: Request, kind: str, asset: str = "", version: str = "") -> None:
        request.state.action = Action.READ
        if request.query_params:
            raise Refusal("invalid_text")
        if kind not in LIMITS or (version and not re.fullmatch(r"v[1-9][0-9]*", version)):
            raise Refusal("not_found", status=404)
        request.state.kind = kind
        request.state.entity = identifier(asset, "id") if asset else ""
        request.state.version = version

    @router.post("/{kind}")
    async def create(request: Request, kind: str) -> JSONResponse:
        identify(request, kind)
        op = mutation(request, Action.CREATE)
        authorize(store.settings, op.actor, "write")
        body = body_of(request)
        validate_asset(kind, body)
        return published(kind, await store.publish(op, kind, body))

    @router.post("/{kind}/{id}/versions")
    async def version(request: Request, kind: str, id: str) -> JSONResponse:
        identify(request, kind, id)
        op = mutation(request, Action.VERSION)
        authorize(store.settings, op.actor, "write")
        expected = if_match(request)
        body = body_of(request)
        if "draftId" in body:
            validate(REFERENCE, body)
            return await save_draft(
                store, op, body["draftId"], body["etag"], target=(kind, id, expected)
            )
        validate_asset(kind, body)
        return published(kind, await store.publish(op, kind, body, id, expected))

    @router.get("/{kind}/{id}")
    @router.get("/{kind}/{id}/versions/{v}")
    async def read(request: Request, kind: str, id: str) -> JSONResponse:
        v = request.path_params.get("v", "")
        identify(request, kind, id, v)
        result = await store.snapshot(request.state.actor, kind, id, v or None)
        request.state.version = result["version"]
        etag = result.pop("etag", None)
        return JSONResponse(result, headers={"ETag": etag} if etag and not v else {})

    @router.api_route("/{kind}/{id}/versions/{v}", methods=["PUT", "PATCH"])
    async def immutable(request: Request, kind: str, id: str, v: str) -> Response:
        identify(request, kind, id, v)
        request.state.action = Action.VERSION
        raise Refusal("immutable_version", status=405)

    @router.delete("/{kind}/{id}")
    @router.delete("/{kind}/{id}/versions/{v}")
    async def delete(request: Request, kind: str, id: str) -> Response:
        v = request.path_params.get("v", "")
        identify(request, kind, id, v)
        op = mutation(request, Action.DELETE)
        done = await store.remove(op, kind, id, v or None)
        return Response(status_code=204 if done else 202)

    return router
