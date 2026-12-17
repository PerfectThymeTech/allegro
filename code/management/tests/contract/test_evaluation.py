"""Check the management server against the independent evaluation OpenAPI contract."""

import asyncio
import json
import time
from hashlib import sha256
from pathlib import Path

import httpx
import jwt
import pytest
from fastapi import HTTPException, Request
from jsonschema import Draft202012Validator

from management_app.security import COOKIE, Principal
from tests.unit import test_security as auth

security = auth.security
signing_key = auth.signing_key
ACTOR, ORIGIN, TENANT = auth.ACTOR, auth.ORIGIN, auth.TENANT
pytestmark = pytest.mark.quick
API = json.loads((Path(__file__).parents[3] / "contracts/evaluation.openapi.json").read_text())
SCHEMAS = API["components"]["schemas"]
ENDPOINT = "https://evaluation.example.invalid"
COUNTS = {"callers": 0, "judges": 0, "datasets": 1}
PAGE = {"items": [], "counts": COUNTS, "total": 0, "nextCursor": None}
DATA = SCHEMAS["Dataset"]["examples"][0]
RATING = SCHEMAS["RatingInput"]["examples"][0]
NOW = "2026-01-01T00:00:00Z"
PIN = {"id": "asset", "version": "v1"}
DRAFT = {"draftId": "draft", "etag": '"new"'}
SNAPSHOT = PIN | {
    "kind": "datasets",
    "updatedAt": NOW,
    "name": DATA["name"],
    "content": DATA,
    "pinnable": True,
    "expiredCases": [],
    "nextExpiryAt": None,
    "reasonCode": None,
}
CASE = SCHEMAS["CaseInput"]["examples"][0].copy()
ORIGIN_INPUT = {"origin": CASE.pop("origin")}


@pytest.fixture
def session(security):
    identity, _ = security
    ticket = identity.sessions.issue(
        Principal(ACTOR, TENANT, int(time.time()) + 300, ("Configuration.Manager",))
    )
    request = Request(
        {
            "type": "http",
            "method": "POST",
            "scheme": "https",
            "headers": [
                (b"cookie", f"{COOKIE}={ticket.cookie}".encode()),
                (b"origin", ORIGIN.encode()),
                (b"x-csrf-token", ticket.csrf.encode()),
                (b"roles", b"Allegro.Administrator"),
            ],
        }
    )
    return identity, request


def client(session, key, handler):
    from management_app.adapters.evaluation import EvaluationClient

    return EvaluationClient(
        identity=session[0],
        endpoint=ENDPOINT,
        key_id="evaluation",
        signing_key=key,
        transport=httpx.MockTransport(handler),
    )


@pytest.mark.parametrize(
    "path,method,operation,status",
    [
        (path, method, operation, status)
        for path, routes in API["paths"].items()
        for method, operation in routes.items()
        if method != "parameters"
        for status in operation["responses"]
        if status.startswith("2") or status == "405"
    ],
)
def test_every_operation_matches_the_versioned_wire_contract(
    session, signing_key, path, method, operation, status
):
    from management_app.adapters.evaluation import OPERATIONS, EvaluationError

    assert API["info"]["version"] == "1.0.0"
    assert set(OPERATIONS) == {
        op["operationId"]
        for path in API["paths"].values()
        for method, op in path.items()
        if method != "parameters"
    }
    ids = {"kind": "datasets", "id": "asset", "draftId": "draft", "v": "v1", "caseId": "case"}
    bodies = {
        "createAsset": DATA,
        "publishVersion": DATA,
        "createDraft": {"kind": "datasets", "changes": {}},
        "replaceDraftChanges": {"name": "Changed"},
        "allocateCase": ORIGIN_INPUT,
        "stageCase": CASE,
        "stageAudio": b"synthetic-wav",
        "createRating": RATING,
    }
    replies = {
        "getCounts": COUNTS,
        "getLatest": SNAPSHOT,
        "getVersion": SNAPSHOT,
        "getCase": CASE
        | {"id": "case", "firstStoredAt": NOW, "expiresAt": None, "status": "active"},
        "playAudio": b"\x00\x01",
        "playStagedAudio": b"\x00\x01",
        "createDraft": DRAFT,
        "allocateCase": {"caseId": "case"},
        "getOwnDraft": DRAFT
        | {"assetId": "asset", "kind": "datasets", "changes": {}, "staging": []},
        "createRating": {"id": "asset"},
        "getRating": RATING | {"id": "asset", "rater": ACTOR, "time": NOW},
    }
    nonces = set()

    async def run():
        name = operation["operationId"]
        params = {
            p.get("name") or p["$ref"].split("/")[-1] for p in operation.get("parameters", [])
        }
        arguments = {"path": {k: v for k, v in ids.items() if "{" + k + "}" in path}}
        if name in bodies:
            arguments["body"] = bodies[name]
        if "IfMatch" in params:
            arguments["etag"] = '"old"'
        if "IdempotencyKey" in params:
            arguments["key"] = "retry"
        if "Limit" in params:
            arguments.update(limit=5, cursor="opaque")
        if "target" in params:
            arguments["target"] = RATING["target"]
        response = operation["responses"][status]
        if "$ref" in response:
            response = API["components"]["responses"][response["$ref"].split("/")[-1]]
        reply = replies.get(name, PAGE if name.startswith("list") else PIN)
        if "content" not in response:
            reply = None
        if status == "405":
            reply = {"code": "immutable_version", "path": "", "correlationId": "pending"}

        def handle(sent):
            assert sent.method == method.upper() and sent.url.path == "/v1" + path.format(**ids)
            assert sent.url.host == "evaluation.example.invalid" and "cookie" not in sent.headers
            assert sent.headers.get("If-Match") == arguments.get("etag")
            assert sent.headers.get("Idempotency-Key") == arguments.get("key")
            if "Limit" in params:
                assert sent.url.params["limit"] == "5" and sent.url.params["cursor"] == "opaque"
            if "target" in params:
                assert json.loads(sent.url.params["target"]) == RATING["target"]
            token = sent.headers["authorization"].removeprefix("Bearer ")
            header = jwt.get_unverified_header(token)
            assert (header["typ"], header["kid"]) == ("evaluation+jwt", "evaluation")
            claims = jwt.decode(
                token,
                signing_key.public_key(),
                algorithms=["RS256"],
                issuer=ORIGIN,
                audience=ENDPOINT,
            )
            assert claims["sub"] == ACTOR and claims["tid"] == TENANT and claims["idtyp"] == "user"
            assert claims["roles"] == ["Configuration.Manager"]
            assert (
                claims["method"] == sent.method and claims["target"] == sent.url.raw_path.decode()
            )
            assert claims["sha256"] == sha256(sent.content).hexdigest()
            assert 0 < claims["exp"] - claims["iat"] <= 60 and claims["jti"] not in nonces
            nonces.add(claims["jti"])
            if "requestBody" in operation:
                spec = operation["requestBody"]["content"][sent.headers["content-type"]]["schema"]
                if name == "stageAudio":
                    assert sent.content == bodies[name]
                else:
                    Draft202012Validator({"components": API["components"], **spec}).validate(
                        json.loads(sent.content)
                    )
            else:
                assert not sent.content
            headers = {
                "Cache-Control": "no-store",
                "X-Correlation-ID": sent.headers["X-Correlation-ID"],
            }
            if "ETag" in response["headers"]:
                headers["ETag"] = '"new"'
            if "Location" in response["headers"]:
                headers["Location"] = "/v1/datasets/asset/versions/v1"
            if isinstance(reply, bytes):
                headers["Content-Type"] = "application/octet-stream"
                return httpx.Response(int(status), headers=headers, content=reply)
            if status == "405":
                reply["correlationId"] = headers["X-Correlation-ID"]
            if reply is not None:
                spec = response["content"]["application/json"]["schema"]
                Draft202012Validator({"components": API["components"], **spec}).validate(reply)
            return httpx.Response(int(status), headers=headers, json=reply)

        adapter = client(session, signing_key, handle)
        if status == "405":
            with pytest.raises(EvaluationError, match="immutable_version"):
                await adapter.call(session[1], name, **arguments)
        else:
            result = await adapter.call(session[1], name, **arguments)
            assert result.status == int(status) and result.body == reply
            assert result.etag == ('"new"' if "ETag" in response["headers"] else None)

    asyncio.run(run())


def test_reservation_replay_and_audio_use_the_returned_id_and_revision(session, signing_key):
    requests = []

    def reply(sent):
        requests.append(sent)
        headers = {
            "X-Correlation-ID": sent.headers["X-Correlation-ID"],
            "Cache-Control": "no-store",
        }
        if sent.method == "POST":
            assert (
                sent.headers["If-Match"] == '"base"'
                and sent.headers["Idempotency-Key"] == "reserve"
            )
            return httpx.Response(
                201,
                json={"caseId": "assigned"},
                headers=headers
                | {
                    "ETag": '"allocated"',
                    "Location": "/v1/drafts/draft/cases/assigned",
                },
            )
        assert sent.url.path == "/v1/drafts/draft/cases/assigned/audio"
        assert sent.headers["If-Match"] == '"allocated"'
        return httpx.Response(204, headers=headers | {"ETag": '"uploaded"'})

    async def run():
        adapter = client(session, signing_key, reply)
        for _ in range(2):
            result = await adapter.allocate_audio(
                session[1],
                "draft",
                '"base"',
                ORIGIN_INPUT["origin"],
                b"wav",
                allocation_key="reserve",
                upload_key="upload",
            )
            assert result == ("assigned", '"uploaded"')
        assert len(requests) == 4
        assert requests[0].headers["Authorization"] != requests[2].headers["Authorization"]

    asyncio.run(run())


def test_local_rejections_precede_transport(session, signing_key):
    from management_app.adapters.evaluation import EvaluationError

    adapter = client(session, signing_key, lambda _: pytest.fail("unexpected transport"))
    for body in (
        DATA | {"classification": "real"},
        DATA | {"source": "recorded_calls"},
        DATA | {"cases": [{"origin": {"sourceType": "recorded_calls"}}]},
    ):
        with pytest.raises(EvaluationError, match="real_data_disabled"):
            asyncio.run(
                adapter.call(
                    session[1], "createAsset", path={"kind": "datasets"}, body=body, key="new"
                )
            )
    with pytest.raises(EvaluationError):
        asyncio.run(
            adapter.call(session[1], "getLatest", path={"kind": "datasets", "id": "../counts"})
        )
    for header in (b"authorization", b"x-csrf-token"):
        request = Request(
            session[1].scope | {"headers": [*session[1].scope["headers"], (header, b"fake")]}
        )
        with pytest.raises(HTTPException):
            asyncio.run(
                adapter.call(
                    request, "createAsset", path={"kind": "datasets"}, body=DATA, key="new"
                )
            )


@pytest.mark.parametrize("status", [403, 409, 422, 503, 302])
def test_fixed_errors_and_no_redirect_or_echo(session, signing_key, status, caplog):
    from management_app.adapters.evaluation import EvaluationError

    codes = {403: "permission_denied", 409: "version_conflict", 422: "invalid_text"}

    def reply(sent):
        correlation = sent.headers["X-Correlation-ID"]
        return httpx.Response(
            status,
            headers={"X-Correlation-ID": correlation, "Cache-Control": "no-store"},
            json={
                "code": codes.get(status, "private-content"),
                "path": "private-content",
                "correlationId": correlation,
            },
        )

    with pytest.raises(EvaluationError) as error:
        asyncio.run(client(session, signing_key, reply).call(session[1], "getCounts"))
    assert error.value.code == codes.get(status, "dependency_unavailable")
    assert "private-content" not in str(error.value) + caplog.text


@pytest.mark.parametrize(
    "body",
    [
        PAGE | {"counts": COUNTS | {"datasets": -1}},
        PAGE | {"total": 1, "items": [SNAPSHOT]},
        PAGE | {"total": 1, "items": [{"kind": "datasets", "pinnable": False}]},
        PAGE | {"total": 1, "items": [{"kind": "datasets", "classification": "real"}]},
    ],
)
def test_malformed_or_restricted_pages_are_not_returned(session, signing_key, body):
    from management_app.adapters.evaluation import EvaluationError

    def reply(sent):
        return httpx.Response(
            200,
            json=body,
            headers={
                "X-Correlation-ID": sent.headers["X-Correlation-ID"],
                "Cache-Control": "no-store",
            },
        )

    with pytest.raises(EvaluationError):
        asyncio.run(
            client(session, signing_key, reply).call(
                session[1], "listAssets", path={"kind": "datasets"}
            )
        )


def test_binding_is_optional_reviewed_and_separate_from_test_permits(monkeypatch, signing_key):
    from cryptography.hazmat.primitives import serialization

    from management_app.fingerprint import fingerprint_of
    from management_app.live import build_resources, reviewed_fingerprint
    from management_app.settings import StartupError
    from tests.unit.test_live_settings import complete, load

    base = complete()
    assert not any(
        name.startswith("evaluation") for name in load(monkeypatch, base).live().non_secret()
    )
    binding = base | {"CALLER_EVALUATION_ENDPOINT": ENDPOINT, "CALLER_EVALUATION_KEY_ID": "eval"}
    reviewed = fingerprint_of(binding)
    assert reviewed != fingerprint_of(base)
    assert reviewed != fingerprint_of(binding | {"CALLER_EVALUATION_KEY_ID": "other"})
    assert reviewed != fingerprint_of(
        binding | {"CALLER_EVALUATION_ENDPOINT": "https://other.invalid"}
    )
    with pytest.raises(StartupError, match="settings_missing"):
        load(monkeypatch, binding).live()
    for bad in ("http://other.invalid", ENDPOINT + "/path", base["CALLER_RUNTIME_ENDPOINT"]):
        with pytest.raises(StartupError, match="settings_invalid"):
            fingerprint_of(binding | {"CALLER_EVALUATION_ENDPOINT": bad})
    pem = signing_key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ).decode()
    live = load(
        monkeypatch,
        binding
        | {
            "CALLER_EVALUATION_KEY_PEM": pem,
            "CALLER_SIGNING_KEY_PEM": pem,
        },
    ).live()
    assert reviewed_fingerprint(live) == reviewed
    assert pem not in repr(live) and "evaluation_key_pem" not in live.non_secret()
    with pytest.raises(StartupError, match="key_invalid"):
        build_resources(live, None, None)
