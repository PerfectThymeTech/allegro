"""Resolve immutable judge pins through the same stores across service restarts."""

import asyncio
import json

from evaluation.api import create_app
from tests.contract.test_schema import CONTRACT
from tests.http import sender

SCHEMAS = json.loads(CONTRACT.read_text(encoding="utf-8"))["components"]["schemas"]
JUDGE = SCHEMAS["Judge"]["examples"][0]
CALLER = SCHEMAS["Caller"]["examples"][0]


def test_exact_scope_and_model_survive_restart_and_newer_versions(
    send, settings, cosmos, records, audit, clock, assertion
):
    async def run():
        original = {
            **JUDGE,
            "type": "llm",
            "model": {"deployment": "synthetic-judge", "version": "1.0"},
            "scope": ["callers"],
        }
        first = await send("POST", "/v1/judges", 201, original)
        versions = f"/v1/judges/{first.json()['id']}/versions"
        second = await send(
            "POST", versions, 201, {**JUDGE, "scope": ["datasets"]}, etag=first.headers["etag"]
        )
        draft = await send(
            "POST",
            "/v1/drafts",
            201,
            {
                "kind": "judges",
                "assetId": first.json()["id"],
                "baseEtag": second.headers["etag"],
                "changes": {**original, "model": {**original["model"], "version": "2.0"}},
            },
        )
        restarted = sender(create_app(settings, cosmos, records, audit, clock.now), assertion)
        third = await restarted("POST", versions, 201, draft.json(), etag=second.headers["etag"])
        pins = [first.json(), third.json()]
        caller = await restarted("POST", "/v1/callers", 201, {**CALLER, "judges": pins})
        refused = await restarted(
            "POST", "/v1/callers", 422, {**CALLER, "judges": [*pins, second.json()]}
        )
        assert refused.json()["code"] == "unknown_target"
        assert refused.json()["path"] == "judges[2]"
        assert (await send("GET", first.headers["location"], 200)).json()["content"] == original
        for pin, version in zip(pins, ("1.0", "2.0"), strict=True):
            snapshot = await send("GET", versions + "/" + pin["version"], 200)
            assert snapshot.json()["content"]["model"]["version"] == version
        await send("DELETE", "/v1/judges/" + first.json()["id"], 204)
        snapshot = await restarted("GET", caller.headers["location"], 200)
        assert snapshot.json()["content"]["judges"] == pins
        assert not any("synthetic-judge" in str(doc) for doc in cosmos.records.values())

    asyncio.run(run())


def test_judge_capacity_counts_assets_not_versions_or_private_drafts(send, cosmos):
    async def run():
        await cosmos.commit("tenant", {"quota:judges": (None, {"count": 49})})
        first = await send("POST", "/v1/judges", 201, JUDGE)
        path = "/v1/judges/" + first.json()["id"]
        await send("POST", path + "/versions", 201, JUDGE, etag=first.headers["etag"])
        draft = await send("POST", "/v1/drafts", 201, {"kind": "judges", "changes": JUDGE})
        save = draft.headers["location"] + "/save"
        blocked = await send("POST", save, 422, etag=draft.headers["etag"])
        assert blocked.json()["code"] == "limit_exceeded"
        await send("DELETE", path, 204)
        created = await send("POST", save, 201, etag=draft.headers["etag"])
        assert created.json()["version"] == "v1"
        assert created.json()["id"] != first.json()["id"]

    asyncio.run(run())
