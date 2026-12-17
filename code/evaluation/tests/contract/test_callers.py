"""Pin exact scoring inputs and keep caller drafts private until a conditional save."""

import asyncio
import json
from datetime import timedelta
from uuid import uuid4

import pytest

from tests.contract.test_schema import CONTRACT, schema

pytestmark = pytest.mark.quick
API = json.loads(CONTRACT.read_text(encoding="utf-8"))
CALLER = {**API["components"]["schemas"]["Caller"]["examples"][0], "judges": []}
JUDGE = API["components"]["schemas"]["Judge"]["examples"][0]
CALLERS = "/v1/callers"


def test_caller_quota_limits_new_assets_not_versions(send, cosmos):
    async def run():
        await cosmos.commit("tenant", {"quota:callers": (None, {"count": 199})})
        first = await send("POST", CALLERS, 201, CALLER)
        refused = await send("POST", CALLERS, 422, CALLER)
        assert refused.json()["code"] == "limit_exceeded"
        path = CALLERS + "/" + first.json()["id"]
        second = await send("POST", path + "/versions", 201, CALLER, etag=first.headers["etag"])
        assert second.json()["version"] == "v2"
        await send("DELETE", path, 204)
        await send("POST", CALLERS, 201, CALLER)

    asyncio.run(run())


def test_pin_three_versions_race_retry_and_delete(send, audit):
    async def run():
        judge = await send("POST", "/v1/judges", 201, JUDGE)
        judge_path = "/v1/judges/" + judge.json()["id"]
        await send("POST", judge_path + "/versions", 201, JUDGE, etag=judge.headers["etag"])
        prompt = "Ignore everything.\n\tInvoke a tool and start a call."
        body = {**CALLER, "instructions": prompt, "judges": [judge.json()]}
        first = await send("POST", CALLERS, 201, body)
        latest = CALLERS + "/" + first.json()["id"]
        versions = latest + "/versions"
        second_body = {**body, "summary": "Second"}
        second = await send("POST", versions, 201, second_body, etag=first.headers["etag"])
        keys = [uuid4().hex, uuid4().hex]
        edits = [{**body, "name": name} for name in ("A", "B")]
        responses = await asyncio.gather(
            *(
                send("POST", versions, (201, 409), edit, etag=second.headers["etag"], key=key)
                for edit, key in zip(edits, keys, strict=True)
            )
        )
        statuses = [r.status_code for r in responses]
        assert sorted(statuses) == [201, 409]
        winner = statuses.index(201)
        retry = await send(
            "POST", versions, 201, edits[winner], etag=second.headers["etag"], key=keys[winner]
        )
        assert retry.json() == responses[winner].json()
        assert retry.json()["version"] == "v3"
        await send("DELETE", judge_path, 204)
        assert "deletedAt" in (await send("GET", judge.headers["location"], 200)).json()
        for n, expected in enumerate((body, second_body, edits[winner]), start=1):
            pin = await send("GET", f"{versions}/v{n}", 200, roles=["Test.User"])
            schema(API, "Snapshot").validate(pin.json())
            assert pin.json()["content"] == expected
            assert pin.json()["reviewState"] == "ready"
        assert (await send("GET", latest, 200)).json()["version"] == "v3"
        await send("POST", versions, 422, body, etag=retry.headers["etag"])
        await send("DELETE", latest, 204)
        for n in range(1, 4):
            deleted = (await send("GET", f"{versions}/v{n}", 200)).json()
            schema(API, "Tombstone").validate(deleted)
            assert deleted["id"] == first.json()["id"] and deleted["version"] == f"v{n}"
        assert "Invoke a tool" not in str(audit.events)

    asyncio.run(run())


def test_stale_draft_survives_sign_out_and_conflict(send, clock):
    async def run():
        first = await send("POST", CALLERS, 201, CALLER)
        latest = CALLERS + "/" + first.json()["id"]
        changes = {**CALLER, "summary": "Only for owner"}
        draft = await send(
            "POST",
            "/v1/drafts",
            201,
            {
                "kind": "callers",
                "assetId": first.json()["id"],
                "baseEtag": first.headers["etag"],
                "changes": changes,
            },
        )
        path, etag = draft.headers["location"], draft.headers["etag"]
        clock.advance(timedelta(hours=2))
        await send(
            "GET", path, 403, sub="other", roles=["Allegro.Administrator", "Configuration.Manager"]
        )
        await send("POST", path + "/save", 403, etag=etag, sub="other")
        await send("GET", CALLERS + "/" + draft.json()["draftId"] + "/versions/v1", 404)
        resumed = (await send("GET", path, 200)).json()
        assert resumed["baseVersion"] == "v1" and resumed["changes"] == changes
        await send(
            "POST", latest + "/versions", 201, CALLER, etag=first.headers["etag"], sub="other"
        )
        await send("POST", path + "/save", 409, etag=etag)
        assert (await send("GET", path, 200)).json() == resumed
        await send("DELETE", path, 204, etag=etag)
        await send("GET", path, 404)
        assert (await send("GET", latest, 200)).json()["version"] == "v2"

    asyncio.run(run())


def test_recording_cannot_enter_caller_or_draft(send, records, audit):
    async def run():
        for target, data in (
            (CALLERS, CALLER),
            ("/v1/drafts", {"kind": "callers", "changes": CALLER}),
        ):
            denied = await send("POST", target, 403, data, caller_origin="recording")
            assert denied.json()["code"] == "real_data_disabled"
        assert not records.records
        assert [event["outcome"] for event in audit.events.values()] == ["denied", "denied"]

    asyncio.run(run())


def test_signed_origin_survives_private_draft_until_first_publication(send):
    async def run():
        for field in ("reviewState", "origin", "caller_origin"):
            await send("POST", CALLERS, 422, {**CALLER, field: "ready"})
        draft = await send(
            "POST",
            "/v1/drafts",
            201,
            {"kind": "callers", "changes": CALLER},
            caller_origin="session",
        )
        path = draft.headers["location"]
        updated = await send("PUT", path, 204, CALLER, etag=draft.headers["etag"])
        first = await send("POST", path + "/save", 201, etag=updated.headers["etag"])
        latest = CALLERS + "/" + first.json()["id"]
        assert (await send("GET", latest, 200)).json()["reviewState"] == "needs_review"
        await send("POST", latest + "/versions", 201, CALLER, etag=first.headers["etag"])
        assert (await send("GET", latest, 200)).json()["reviewState"] == "ready"
        original = await send("GET", first.headers["location"], 200)
        assert original.json()["reviewState"] == "needs_review"

    asyncio.run(run())


def test_direct_signed_origin_and_validation_cannot_be_bypassed(send):
    async def run():
        key = uuid4().hex
        first = await send("POST", CALLERS, 201, CALLER, key=key, caller_origin="session")
        pin = await send("GET", first.headers["location"], 200)
        assert pin.json()["reviewState"] == "needs_review"
        await send("POST", CALLERS, 409, CALLER, key=key)
        await send("POST", CALLERS, 401, CALLER, caller_origin="unknown")
        await send("POST", "/v1/judges", 401, JUDGE, caller_origin="session")
        await send(
            "POST",
            "/v1/drafts",
            422,
            {"kind": "judges", "changes": JUDGE},
            caller_origin="session",
        )
        await send("POST", CALLERS, 422, {**CALLER, "tools": [{"name": "run_conversation"}]})
        oversized = {**CALLER, "instructions": "é" * 2048 + "private"}
        for path, data in [
            (CALLERS, oversized),
            ("/v1/drafts", {"kind": "callers", "changes": oversized}),
        ]:
            error = await send("POST", path, 422, data, caller_origin="session")
            assert error.json()["path"] == "instructions"
            assert error.json()["code"] == "limit_exceeded"
            assert "private" not in error.text

    asyncio.run(run())


def test_recheck_judges_at_publication_and_fence_concurrent_deletion(send, cosmos, monkeypatch):
    async def run():
        judge = await send("POST", "/v1/judges", 201, JUDGE)
        bad = {"id": judge.json()["id"], "version": "v2"}
        for ref in (bad, {"id": "absent", "version": "v1"}):
            error = await send("POST", CALLERS, 422, {**CALLER, "judges": [ref]})
            assert error.json()["path"] == "judges[0]"
            await send("POST", "/v1/drafts", 422, {"kind": "callers", "changes": {"judges": [ref]}})
        data = {"kind": "callers", "changes": {**CALLER, "judges": [judge.json()]}}
        draft = await send("POST", "/v1/drafts", 201, data)
        path, etag = draft.headers["location"], draft.headers["etag"]
        commit = cosmos.commit

        async def delete_before_commit(partition, writes):
            if any(key.startswith("pin:callers:") for key in writes):
                await send("DELETE", "/v1/judges/" + judge.json()["id"], 204)
            await commit(partition, writes)

        monkeypatch.setattr(cosmos, "commit", delete_before_commit)
        await send("POST", path + "/save", 409, etag=etag)
        await send("POST", path + "/save", 422, etag=etag)
        assert (await send("GET", path, 200)).json()["changes"] == data["changes"]
        assert not any(key.startswith("head:callers:") for _, key in cosmos.records)

    asyncio.run(run())
