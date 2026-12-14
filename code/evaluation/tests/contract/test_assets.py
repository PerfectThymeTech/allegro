"""Exercise shared asset and private draft operations against the published schemas."""

import asyncio
import json
from uuid import uuid4

import httpx
import pytest

from evaluation.api import create_app
from tests.contract.test_schema import CONTRACT, schema
from tests.doubles import Cosmos

pytestmark = pytest.mark.quick
API = json.loads(CONTRACT.read_text(encoding="utf-8"))


@pytest.fixture(params=["Caller", "Judge", "Dataset"])
def asset(request):
    body = API["components"]["schemas"][request.param]["examples"][0]
    if request.param == "Caller":
        body = {**body, "judges": []}
    return request.param.lower() + "s", body


@pytest.fixture
def send(settings, cosmos, audit, clock, assertion):
    app = create_app(settings, cosmos, Cosmos(), audit, clock.now)

    async def request(method, target, status, body=None, *, etag=None, key=None, **claims):
        raw = b"" if body is None else json.dumps(body).encode()
        headers = {
            "Authorization": "Bearer " + assertion(method, target, raw, **claims),
            "Content-Type": "application/json",
            "Idempotency-Key": key or uuid4().hex,
        }
        if etag is not None:
            headers["If-Match"] = etag
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://evaluation"
        ) as client:
            response = await client.request(method, target, content=raw, headers=headers)
        assert response.status_code == status, response.text
        assert response.headers["cache-control"] == "no-store"
        if status >= 400:
            schema(API, "Error").validate(response.json())
        return response

    return request


def test_conditional_asset_lifecycle(send, asset, audit):
    kind, body = asset

    async def run():
        path = "/v1/" + kind
        key = uuid4().hex
        first = await send("POST", path, 201, body, key=key)
        schema(API, "Receipt").validate(first.json())
        assert first.json()["version"] == "v1"
        again = await send("POST", path, 201, body, key=key)
        assert again.json() == first.json() and len(audit.events) == 1
        await send("POST", path, 409, {**body, "name": "Different"}, key=key)
        await send("POST", path, 403, body, key=key, roles=["Test.User"])
        latest = path + "/" + first.json()["id"]
        versions = latest + "/versions"
        pin = versions + "/v1"
        assert first.headers["location"] == pin
        etag = first.headers["etag"]
        await send("POST", versions, 428, body)
        second = await send("POST", versions, 201, {**body, "name": "Second"}, etag=etag)
        assert second.json()["version"] == "v2" and second.headers["etag"] != etag
        await send("POST", versions, 409, body, etag=etag)
        for method in ("PUT", "PATCH"):
            error = await send(method, pin, 405, body)
            assert error.json()["code"] == "immutable_version"
        original = await send("GET", pin, 200, roles=["Test.User"])
        schema(API, "Snapshot").validate(original.json())
        assert original.json()["content"] == body
        current = await send("GET", latest, 200)
        assert current.json()["name"] == "Second"
        assert current.headers["etag"] == second.headers["etag"]
        await send("DELETE", latest + "?v=v1", 422)
        await send("DELETE", pin, 204 if kind == "datasets" else 405)
        await send("DELETE", latest, 204)
        deleted = await send("GET", pin, 200)
        schema(API, "Tombstone").validate(deleted.json())
        await send("GET", latest, 404)

    asyncio.run(run())


def test_owner_only_drafts_and_conditional_save(send, asset, audit):
    kind, body = asset

    async def run():
        data = {"kind": kind, "changes": {"name": "Private"}}
        draft = await send("POST", "/v1/drafts", 201, data)
        schema(API, "DraftReference").validate(draft.json())
        path = draft.headers["location"]
        etag = draft.headers["etag"]
        await send("GET", path, 403, sub="other")
        await send("DELETE", path, 403, sub="other", etag=etag)
        await send("POST", path + "/save", 422, etag=etag)
        read = await send("GET", path, 200)
        schema(API, "Draft").validate(read.json())
        updated = await send("PUT", path, 204, body, etag=etag)
        await send("PUT", path, 409, body, etag=etag)
        current = updated.headers["etag"]
        key = uuid4().hex
        saved = await send("POST", path + "/save", 201, etag=current, key=key)
        retry = await send("POST", path + "/save", 201, etag=current, key=key)
        assert retry.json() == saved.json()
        assert saved.json() == {"id": read.json()["assetId"], "version": "v1"}
        await send("GET", path, 404)
        base = saved.headers["etag"]
        data.update(assetId=saved.json()["id"], baseEtag=base, changes=body)
        existing = await send("POST", "/v1/drafts", 201, data)
        versions = f"/v1/{kind}/{saved.json()['id']}/versions"
        published = await send("POST", versions, 201, existing.json(), etag=base)
        assert published.json()["version"] == "v2"
        await send("GET", existing.headers["location"], 404)
        data["baseEtag"] = published.headers["etag"]
        discard = await send("POST", "/v1/drafts", 201, data)
        await send("DELETE", discard.headers["location"], 204, etag=discard.headers["etag"])
        await send("GET", discard.headers["location"], 404)
        pending = await send("POST", "/v1/drafts", 201, data)
        await send("DELETE", f"/v1/{kind}/{saved.json()['id']}", 204)
        closed = [
            event["entityId"]
            for event in audit.events.values()
            if event["action"] == "discard" and event["outcome"] == "success"
        ]
        assert closed == [d.json()["draftId"] for d in (draft, existing, discard, pending)]

    asyncio.run(run())


def test_invalid_draft_paths_are_service_defined(send):
    async def run():
        for changes in ({"unknown-private-key": "value"}, {"name": "../unknown-private-key"}):
            response = await send(
                "POST", "/v1/drafts", 422, {"kind": "callers", "changes": changes}
            )
            assert "unknown-private-key" not in response.text

    asyncio.run(run())


def test_real_data_denied_and_audit_failure_blocks_disclosure(send, audit):
    body = API["components"]["schemas"]["Dataset"]["examples"][0]

    async def run():
        await send("POST", "/v1/datasets", 403, {**body, "classification": "real"})
        await send("POST", "/v1/datasets", 422, {**body, "source": "recorded_calls"})
        await send("POST", "/v1/datasets", 422, {**body, "cases": [{"audio": "private"}]})
        audit.fail_next("append", TimeoutError())
        key = uuid4().hex
        await send("POST", "/v1/datasets", 503, body, key=key)
        saved = await send("POST", "/v1/datasets", 201, body, key=key)
        audit.fail_next("append", TimeoutError())
        failed = await send("GET", saved.headers["location"], 503)
        assert body["name"] not in failed.text
        outcomes = [e["outcome"] for e in audit.events.values() if e["action"] == "create"]
        assert outcomes == ["denied", "denied", "denied", "success"]

    asyncio.run(run())
