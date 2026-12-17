"""Server-only client for evaluation 1.0.0. Never forward browser credentials."""

import asyncio
import json
import re
import time
from dataclasses import dataclass, field
from hashlib import sha256
from typing import Any
from uuid import uuid4

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey
from fastapi import HTTPException, Request

from management_app.security import IdentityService
from management_app.settings import EVALUATION_ORIGIN, KEY_ID

ASSET = "/{kind}/{id}"
VERSIONS = ASSET + "/versions"
VERSION = VERSIONS + "/{v}"
CASES = "/datasets/{id}/versions/{v}/cases"
DRAFT = "/drafts/{draftId}"
STAGED = DRAFT + "/cases/{caseId}"
OPERATIONS = {
    "getCounts": ("GET", "/counts"),
    "listAssets": ("GET", "/{kind}"),
    "createAsset": ("POST", "/{kind}"),
    "getLatest": ("GET", ASSET),
    "deleteAsset": ("DELETE", ASSET),
    "listVersions": ("GET", VERSIONS),
    "publishVersion": ("POST", VERSIONS),
    "getVersion": ("GET", VERSION),
    "refuseVersionReplacement": ("PUT", VERSION),
    "refuseVersionEdit": ("PATCH", VERSION),
    "deleteDatasetVersion": ("DELETE", VERSION),
    "listCases": ("GET", CASES),
    "getCase": ("GET", CASES + "/{caseId}"),
    "playAudio": ("GET", CASES + "/{caseId}/audio"),
    "listOwnDrafts": ("GET", "/drafts"),
    "createDraft": ("POST", "/drafts"),
    "getOwnDraft": ("GET", DRAFT),
    "replaceDraftChanges": ("PUT", DRAFT),
    "discardDraft": ("DELETE", DRAFT),
    "allocateCase": ("POST", DRAFT + "/cases"),
    "stageCase": ("PUT", STAGED),
    "playStagedAudio": ("GET", STAGED + "/audio"),
    "stageAudio": ("PUT", STAGED + "/audio"),
    "publishDraft": ("POST", DRAFT + "/save"),
    "listRatings": ("GET", "/ratings"),
    "createRating": ("POST", "/ratings"),
    "getRating": ("GET", "/ratings/{id}"),
}
CONDITIONAL = {
    "publishVersion",
    "replaceDraftChanges",
    "discardDraft",
    "allocateCase",
    "stageCase",
    "stageAudio",
    "publishDraft",
}
REVISION = (CONDITIONAL - {"discardDraft"}) | {
    "getLatest",
    "getOwnDraft",
    "createAsset",
    "createDraft",
}
ERRORS = {
    401: {"authentication_required"},
    403: {"permission_denied", "real_data_disabled"},
    404: {"not_found"},
    405: {"immutable_version"},
    409: {"version_conflict"},
    410: {"case_expired"},
    413: {"audio_too_large"},
    422: {
        "invalid_text",
        "limit_exceeded",
        "invalid_threshold",
        "invalid_rating",
        "invalid_audio",
        "audio_required",
        "transcript_required",
        "transcript_incomplete",
        "classification_downgrade",
        "recorded_calls_require_real",
        "unverified_origin",
        "unknown_scenario_code",
        "unknown_target",
        "dataset_case_expired",
    },
    428: {"precondition_required"},
    429: {"throttled"},
    503: {"dependency_unavailable"},
}
ID = re.compile(r"[A-Za-z0-9_-]{1,128}")
ETAG = re.compile(r'"[!#-~]{1,256}"')
KINDS = {"callers", "judges", "datasets"}
MAX_PCM = 28_800_000
type Document = dict[str, Any]


class EvaluationError(Exception):
    def __init__(self, code: str = "dependency_unavailable") -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class Result:
    status: int
    body: Document | bytes | None = field(repr=False)
    etag: str | None


def _ordinary(value: Any) -> None:
    if isinstance(value, dict):
        if (
            value.get("classification") == "real"
            or value.get("source") == "recorded_calls"
            or value.get("sourceType") == "recorded_calls"
            or value.get("callerOrigin") == "recording"
        ):
            raise EvaluationError("real_data_disabled")
        for child in value.values():
            _ordinary(child)
    elif isinstance(value, list | tuple):
        for child in value:
            _ordinary(child)


def _counts(value: Any) -> None:
    if (
        not isinstance(value, dict)
        or value.keys() != KINDS
        or any(type(n) is not int or n < 0 for n in value.values())
    ):
        raise EvaluationError()


def _visible_asset(item: Any) -> None:
    if not isinstance(item, dict):
        raise EvaluationError()
    if "deletedAt" in item:
        if item.keys() - {"id", "version", "deletedAt", "counts"}:
            raise EvaluationError()
        return
    if item.get("kind") not in KINDS:
        raise EvaluationError()
    if item["kind"] == "datasets" and (
        item.get("pinnable") is not True
        or item.get("expiredCases") != []
        or item.get("reasonCode", "") is not None
        or item.get("nextExpiryAt", "") is not None
    ):
        raise EvaluationError("real_data_disabled")


async def _result(response: httpx.Response, name: str, correlation: str) -> Result:
    headers, status = response.headers, response.status_code
    if (
        headers.get("x-correlation-id") != correlation
        or headers.get("cache-control") != "no-store"
        or headers.get("content-encoding", "identity") != "identity"
    ):
        raise EvaluationError()
    audio = status == 200 and name in {"playAudio", "playStagedAudio"}
    maximum = MAX_PCM if audio else 4_000_000 if status < 300 else 4096
    data = bytearray()
    async for chunk in response.aiter_bytes():
        if len(data) + len(chunk) > maximum:
            raise EvaluationError()
        data.extend(chunk)
    if status >= 300:
        if status not in ERRORS:
            raise EvaluationError()
        error = json.loads(data)
        if (
            not isinstance(error, dict)
            or error.get("correlationId") != correlation
            or error.get("code") not in ERRORS[status]
        ):
            raise EvaluationError()
        raise EvaluationError(error["code"])
    method = OPERATIONS[name][0]
    expected = {"GET": {200}, "POST": {201}, "PUT": {204}, "DELETE": {202, 204}}
    if status not in expected.get(method, set()) or name.startswith("refuse"):
        raise EvaluationError()
    etag = headers.get("etag") if name in REVISION else None
    if name in REVISION and not ETAG.fullmatch(etag or ""):
        raise EvaluationError()
    if status in {202, 204}:
        if data:
            raise EvaluationError()
        return Result(status, None, etag)
    media = headers.get("content-type", "").partition(";")[0]
    if audio:
        if media != "application/octet-stream" or not data or len(data) % 2:
            raise EvaluationError()
        return Result(status, bytes(data), etag)
    if media != "application/json" or (status == 201 and not headers.get("location")):
        raise EvaluationError()
    body = json.loads(data)
    if not isinstance(body, dict):
        raise EvaluationError()
    _ordinary(body)
    if name == "getCounts":
        _counts(body)
    if name.startswith("list"):
        _counts(body.get("counts"))
        if (
            body.keys() != {"counts", "total", "items", "nextCursor"}
            or not isinstance(body["items"], list)
            or type(body["total"]) is not int
            or not len(body["items"]) <= min(body["total"], 100)
            or not isinstance(body["nextCursor"], str | None)
        ):
            raise EvaluationError()
        if name in {"listAssets", "listVersions"}:
            for item in body["items"]:
                _visible_asset(item)
                if "content" in item:
                    raise EvaluationError()
    if name in {"getVersion", "getLatest"}:
        _visible_asset(body)
    if name == "allocateCase" and not ID.fullmatch(body.get("caseId", "")):
        raise EvaluationError()
    return Result(status, body, etag)


@dataclass(frozen=True, slots=True, kw_only=True)
class EvaluationClient:
    identity: IdentityService = field(repr=False)
    endpoint: str
    key_id: str
    signing_key: RSAPrivateKey = field(repr=False)
    transport: httpx.AsyncBaseTransport | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if not EVALUATION_ORIGIN.fullmatch(self.endpoint) or not KEY_ID.fullmatch(self.key_id):
            raise ValueError("invalid_evaluation_binding")

    async def call(
        self,
        request: Request,
        name: str,
        *,
        path: dict[str, str] | None = None,
        body: Document | bytes | None = None,
        key: str | None = None,
        etag: str | None = None,
        limit: int | None = None,
        cursor: str | None = None,
        target: Document | None = None,
    ) -> Result:
        if name not in OPERATIONS:
            raise EvaluationError("invalid_text")
        method, template = OPERATIONS[name]
        write = method != "GET"
        if (
            request.scope["scheme"] != "https"
            or request.headers.getlist("authorization")
            or len(request.headers.getlist("cookie")) != 1
            or len(request.headers.getlist("origin")) > 1
            or (write and len(request.headers.getlist("x-csrf-token")) != 1)
        ):
            raise HTTPException(403, "permission_denied")
        session = self.identity.browser_session(request, mutation=write)
        principal = session.principal
        params = path or {}
        if (
            params.keys() != set(re.findall(r"{(\w+)}", template))
            or any(
                not isinstance(value, str) or not ID.fullmatch(value) for value in params.values()
            )
            or ("v" in params and not re.fullmatch(r"v[1-9][0-9]*", params["v"]))
            or ("kind" in params and params["kind"] not in KINDS)
            or (name == "deleteDatasetVersion" and params["kind"] != "datasets")
            or (write and not name.startswith("refuse")) != (key is not None)
            or (key is not None and not ID.fullmatch(key))
            or (name in CONDITIONAL) != (etag is not None)
            or (etag is not None and not ETAG.fullmatch(etag))
            or (not name.startswith("list") and (limit is not None or cursor is not None))
            or (limit is not None and (type(limit) is not int or not 1 <= limit <= 100))
            or (cursor is not None and not re.fullmatch(r"[!-~]{1,512}", cursor))
            or (name == "listRatings") != (target is not None)
        ):
            raise EvaluationError("invalid_text")
        query = {}
        if limit is not None:
            query["limit"] = str(limit)
        if cursor is not None:
            query["cursor"] = cursor
        if target is not None:
            fields = set(target)
            if fields not in ({"runId", "itemId"}, {"datasetId", "version", "caseId"}) or any(
                not isinstance(v, str) or not ID.fullmatch(v) for v in target.values()
            ):
                raise EvaluationError("invalid_rating")
            query["target"] = json.dumps(target, separators=(",", ":"))
        correlation = uuid4().hex
        headers = {"X-Correlation-ID": correlation, "Cache-Control": "no-store"}
        if key:
            headers["Idempotency-Key"] = key
        if etag:
            headers["If-Match"] = etag
        raw = b""
        if name == "stageAudio":
            if not isinstance(body, bytes):
                raise EvaluationError("invalid_audio")
            if len(body) > MAX_PCM + 44:
                raise EvaluationError("audio_too_large")
            raw, headers["Content-Type"] = body, "audio/wav"
        elif method in {"POST", "PUT"} and name not in {"publishDraft", "refuseVersionReplacement"}:
            if not isinstance(body, dict):
                raise EvaluationError("invalid_text")
            try:
                _ordinary(body)
                raw = json.dumps(
                    body, ensure_ascii=False, allow_nan=False, separators=(",", ":")
                ).encode()
            except TypeError, ValueError, RecursionError:
                raise EvaluationError("invalid_text") from None
            if len(raw) > 4_000_000:
                raise EvaluationError("limit_exceeded")
            headers["Content-Type"] = "application/json"
        elif body is not None:
            raise EvaluationError("invalid_text")
        url = self.endpoint + "/v1" + template.format(**params)
        sent = httpx.Request(method, url, headers=headers, params=query, content=raw)
        issued = int(time.time())
        claims = {
            "iss": self.identity.policy.origin,
            "aud": self.endpoint,
            "idtyp": "user",
            "sub": principal.actor_id,
            "tid": principal.tenant_id,
            "roles": list(principal.roles),
            "iat": issued,
            "exp": min(issued + 60, int(session.expires_at)),
            "jti": uuid4().hex,
            "method": method,
            "target": sent.url.raw_path.decode("ascii"),
            "sha256": sha256(raw).hexdigest(),
        }
        sent.headers["Authorization"] = "Bearer " + jwt.encode(
            claims,
            self.signing_key,
            algorithm="RS256",
            headers={"typ": "evaluation+jwt", "kid": self.key_id},
        )
        # A single transport exchange: no cookie jar, redirects, ambient proxy or URL logging.
        async with self.transport or httpx.AsyncHTTPTransport(trust_env=False) as transport:
            try:
                async with asyncio.timeout(30):
                    response = await transport.handle_async_request(sent)
                    try:
                        return await _result(response, name, correlation)
                    finally:
                        await response.aclose()
            except httpx.HTTPError, TimeoutError, ValueError, TypeError, RecursionError:
                raise EvaluationError() from None

    async def allocate_audio(
        self,
        request: Request,
        draft_id: str,
        etag: str,
        origin: Document,
        wav: bytes,
        *,
        allocation_key: str,
        upload_key: str,
    ) -> tuple[str, str]:
        path = {"draftId": draft_id}
        reserved = await self.call(
            request,
            "allocateCase",
            path=path,
            etag=etag,
            key=allocation_key,
            body={"origin": origin},
        )
        if not isinstance(reserved.body, dict) or not reserved.etag:
            raise EvaluationError()
        case_id = reserved.body["caseId"]
        uploaded = await self.call(
            request,
            "stageAudio",
            path={**path, "caseId": case_id},
            etag=reserved.etag,
            key=upload_key,
            body=wav,
        )
        if not uploaded.etag:
            raise EvaluationError()
        return case_id, uploaded.etag
