"""Personal-data admission, historical protection and source-owner assertions."""

import asyncio
import json
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from evaluation.api import create_app
from evaluation.settings import ADMIN, EDITOR, READER
from tests.http import sender
from tests.samples import DATA, FRESH, PCM, REAL, TEXT, VOICE, copy_of, stage_voice, wav

pytestmark = pytest.mark.quick


def test_protected_access_disabled_delete_and_audit(dataset_api, records, audit, blob):
    async def run():
        for body, status, code in [
            (REAL, 403, "real_data_disabled"),
            ({**DATA, "classification": "real"}, 403, "real_data_disabled"),
            ({**DATA, "source": "recorded_calls"}, 422, "recorded_calls_require_real"),
        ]:
            for path, data in [
                ("/v1/datasets", body),
                ("/v1/drafts", {"kind": "datasets", "changes": body}),
            ]:
                result = await dataset_api(
                    "POST", path, status, data, roles=[EDITOR, ADMIN, READER]
                )
                assert result.json()["code"] == code
        assert not records.records and not blob.objects
        assert [e["outcome"] for e in audit.events.values()] == ["denied"] * 6
        assert DATA["name"] not in str(audit.events)

    asyncio.run(run())


@pytest.mark.parametrize("marker", ["head", "pin", "member", "recorded"])
def test_history_copy_and_replay_recheck_policy(marker, dataset_api, cosmos, records, audit, blob):
    async def run():
        body = {**DATA, "cases": [{**TEXT, **FRESH}]}
        saved = await dataset_api("POST", "/v1/datasets", 201, body, key="original")
        pin = saved.headers["location"]
        asset = saved.json()["id"]
        case = (await dataset_api("GET", pin, 200)).json()["content"]["cases"][0]
        if marker == "head":
            cosmos.records["tenant", "head:datasets:" + asset]["policy"] = "real"
        elif marker == "pin":
            cosmos.records["tenant", f"pin:datasets:{asset}:v1"]["real"] = True
        elif marker == "recorded":
            record = next(item for item in records.records.values() if "content" in item)
            record["content"]["source"] = "recorded_calls"
        else:
            chunk = next(item for item in records.records.values() if "entries" in item)
            chunk["entries"][0][1]["sourcePolicy"] = "real"
        blob.fail_next("read", AssertionError("restricted payload"))
        records.reads.clear()
        for path in (
            pin,
            pin + "/cases",
            pin + "/cases/" + case,
            pin + "/cases/" + case + "/audio",
        ):
            for roles in ([EDITOR], ["Test.User"], [ADMIN], [READER], [EDITOR, ADMIN, READER]):
                response = await dataset_api("GET", path, 403, roles=roles)
                events = [
                    e
                    for e in audit.events.values()
                    if e["correlationId"] == response.headers["x-correlation-id"]
                ]
                assert len(events) == 1 and events[0]["outcome"] == "denied"
                assert "expiresAt" not in response.text
        copy = copy_of(saved, case)
        await dataset_api("POST", "/v1/datasets", 403, body, key="original")
        denied = await dataset_api("POST", "/v1/datasets", 403, {**DATA, "cases": [copy]})
        reads = [
            e
            for e in audit.events.values()
            if e["action"] == "read" and e["correlationId"] == denied.headers["x-correlation-id"]
        ]
        assert len(reads) == 1 and reads[0]["entityId"] == asset and reads[0]["outcome"] == "denied"
        await dataset_api("POST", pin[:-3], 403, DATA, etag=saved.headers["etag"])
        private = await dataset_api(
            "POST", "/v1/drafts", 201, {"kind": "datasets", "changes": DATA}
        )
        await dataset_api(
            "POST", private.headers["location"] + "/cases", 403, copy, etag=private.headers["etag"]
        )
        await dataset_api("DELETE", pin, 403, roles=[ADMIN, READER])
        assert "read" in blob.failures
        publication = cosmos.records["tenant", f"pin:datasets:{asset}:v1"]["publication"]
        assert publication not in records.reads
        await dataset_api("DELETE", pin, 204)
        assert not blob.objects and TEXT["name"] not in str(audit.events)
        await dataset_api("GET", pin, 403)

    asyncio.run(run())


def test_restricted_draft_only_allows_owner_discard(dataset_api, cosmos, blob):
    async def run():
        path, case, etag = await stage_voice(dataset_api)
        cosmos.records["tenant", "draft:" + path.split("/")[-1]]["real"] = True
        audio = f"{path}/cases/{case}/audio"
        blob.fail_next("read", AssertionError("restricted draft"))
        for method, target, body in [
            ("GET", path, None),
            ("GET", audio, None),
            ("PUT", path, DATA),
            ("POST", path + "/save", None),
            ("POST", path + "/cases", FRESH),
            ("PUT", audio, wav()),
            ("PUT", audio, b"invalid"),
        ]:
            await dataset_api(
                method,
                target,
                403,
                body,
                roles=[EDITOR, ADMIN, READER],
                etag=etag,
                media="audio/wav" if isinstance(body, bytes) else "application/json",
            )
        await dataset_api("DELETE", path, 403, sub="other", etag=etag)
        assert "read" in blob.failures
        await dataset_api("DELETE", path, 204, etag=etag)
        assert not blob.objects

    asyncio.run(run())


def test_replay_cannot_ignore_restricted_draft_base(dataset_api, cosmos, records, audit):
    async def run():
        saved = await dataset_api("POST", "/v1/datasets", 201, DATA)
        asset = saved.json()["id"]
        draft = {
            "kind": "datasets",
            "assetId": asset,
            "baseEtag": saved.headers["etag"],
            "changes": DATA,
        }
        initial = await dataset_api("POST", "/v1/drafts", 201, draft, key="replay")
        cosmos.records["tenant", "head:datasets:" + asset]["policy"] = "real"
        records.reads.clear()
        await dataset_api("POST", "/v1/drafts", 403, draft, key="replay")
        path = initial.headers["location"]
        await dataset_api("GET", path, 403)
        await dataset_api("POST", path + "/save", 403, etag=initial.headers["etag"])
        assert not records.reads
        await dataset_api("DELETE", path, 204, etag=initial.headers["etag"])
        assert [e["outcome"] for e in audit.events.values()][-4:] == ["denied"] * 3 + ["success"]

    asyncio.run(run())


def test_source_owner_binds_reference_time_digest_and_classification(
    settings, cosmos, records, audit, clock, assertion, blob, catalogue, signing_key
):
    async def run():
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        trust = replace(settings, source_owners={"chat": ("conversations", key.public_key())})
        send = sender(
            create_app(trust, cosmos, records, audit, clock.now, blob=blob, catalogue=catalogue),
            assertion,
        )
        now = int(clock.now().timestamp())
        first = (clock.now() - timedelta(days=5)).isoformat()
        claims = {
            "iss": "conversations",
            "aud": "evaluation",
            "iat": now,
            "exp": now + 60,
            "tid": "tenant",
            "sourceType": "chat",
            "sourceId": "sample",
            "classification": "synthetic",
            "firstStoredAt": first,
            "sha256": sha256(
                json.dumps(TEXT, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest(),
        }

        def signed(data, signer=key):
            return {
                "kind": "trusted_source_reference",
                "sourceType": "chat",
                "sourceId": "sample",
                "attestation": jwt.encode(
                    data, signer, algorithm="RS256", headers={"typ": "evaluation-source+jwt"}
                ),
            }

        origin = signed(claims)
        for field in claims:
            for invalid in [
                {k: v for k, v in claims.items() if k != field},
                {**claims, field: "wrong"},
            ]:
                case = {**TEXT, "origin": signed(invalid)}
                failed = await send("POST", "/v1/datasets", 422, {**DATA, "cases": [case]})
                assert failed.json()["code"] == "unverified_origin"
        for bad in [
            signed(claims, signing_key),
            signed({**claims, "exp": now}),
            signed({**claims, "firstStoredAt": (clock.now() + timedelta(seconds=1)).isoformat()}),
        ]:
            await send("POST", "/v1/datasets", 422, {**DATA, "cases": [{**TEXT, "origin": bad}]})
        case = {**TEXT, "origin": origin}
        restricted = signed({**claims, "classification": "real"})
        refused = await send(
            "POST", "/v1/datasets", 403, {**DATA, "cases": [{**TEXT, "origin": restricted}]}
        )
        assert refused.json()["code"] == "real_data_disabled"
        await send("POST", "/v1/datasets", 422, {**DATA, "cases": [{**case, "name": "changed"}]})
        assert not blob.objects
        saved = await send("POST", "/v1/datasets", 201, {**DATA, "cases": [case]})
        path = saved.headers["location"]
        case_id = (await send("GET", path, 200, roles=[ADMIN])).json()["content"]["cases"][0]
        detail = await send("GET", path + "/cases/" + case_id, 200, roles=["Test.User"])
        assert detail.json()["firstStoredAt"] == first
        assert origin["attestation"] not in str((records.records, cosmos.records, audit.events))
        voice = signed(
            {
                **claims,
                "sha256": sha256(
                    json.dumps(VOICE, sort_keys=True, separators=(",", ":")).encode()
                ).hexdigest(),
                "audioSha256": sha256(PCM).hexdigest(),
            }
        )
        owner = [EDITOR, READER]
        draft = await send(
            "POST", "/v1/drafts", 201, {"kind": "datasets", "changes": DATA}, roles=owner
        )
        path = draft.headers["location"]
        reserved = await send(
            "POST", path + "/cases", 201, {"origin": voice}, roles=owner, etag=draft.headers["etag"]
        )
        uri = reserved.headers["location"]
        etag = reserved.headers["etag"]
        await send("PUT", uri, 422, {**VOICE, "name": "different"}, roles=owner, etag=etag)
        await send(
            "PUT", uri + "/audio", 422, wav(PCM[:2]), media="audio/wav", roles=owner, etag=etag
        )
        edited = await send("PUT", uri, 204, VOICE, roles=owner, etag=etag)
        staged = await send(
            "PUT",
            uri + "/audio",
            204,
            wav(),
            media="audio/wav",
            roles=owner,
            etag=edited.headers["etag"],
        )
        await send("POST", path + "/save", 201, roles=owner, etag=staged.headers["etag"])
        assert voice["attestation"] not in str((records.records, cosmos.records, audit.events))

    asyncio.run(run())
