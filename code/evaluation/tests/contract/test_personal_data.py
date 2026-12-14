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
from tests.samples import DATA, FRESH, PCM, REAL, TEXT, VOICE, copy_of, publish_text, wav

pytestmark = pytest.mark.quick


def test_protected_access_disabled_delete_and_audit(protected, dataset_api, audit, blob):
    async def run():
        await dataset_api("POST", "/v1/datasets", 403, REAL, roles=[EDITOR, ADMIN])
        wrong = {**DATA, "source": "recorded_calls"}
        for path, body in [
            ("/v1/datasets", wrong),
            ("/v1/drafts", {"kind": "datasets", "changes": wrong}),
        ]:
            result = await protected("POST", path, 422, body)
            assert result.json()["code"] == "recorded_calls_require_real"
        saved, case = await publish_text(protected)
        pin = saved.headers["location"]
        for path in (pin, pin + "/cases", pin + "/cases/" + case):
            for roles, status in [
                ([EDITOR], 403),
                (["Test.User"], 403),
                ([ADMIN], 200),
                ([READER], 200),
            ]:
                before = len(audit.events)
                response = await protected("GET", path, status, roles=roles)
                assert len(audit.events) == before + 1
                event = list(audit.events.values())[-1]
                assert event["correlationId"] == response.headers["x-correlation-id"]
                assert event["outcome"] == ("denied" if status == 403 else "success")
            await dataset_api("GET", path, 403, roles=[ADMIN])
        await dataset_api("DELETE", pin, 204)
        assert not blob.objects and TEXT["name"] not in str(audit.events)

    asyncio.run(run())


def test_raise_protects_history_staging_and_all_copy_paths(protected, dataset_api, audit):
    async def run():
        saved, case = await publish_text(protected, DATA)
        pin = saved.headers["location"]
        draft = await protected(
            "POST",
            "/v1/drafts",
            201,
            {
                "kind": "datasets",
                "assetId": saved.json()["id"],
                "baseEtag": saved.headers["etag"],
                "changes": DATA,
            },
        )
        path = draft.headers["location"]
        reserved = await protected("POST", path + "/cases", 201, FRESH, etag=draft.headers["etag"])
        audio = reserved.headers["location"] + "/audio"
        staged = await protected(
            "PUT", audio, 204, wav(), media="audio/wav", etag=reserved.headers["etag"]
        )
        raised = await protected("POST", pin[:-3], 201, REAL, etag=saved.headers["etag"])
        await protected("GET", pin, 403, roles=[EDITOR])
        assert (await protected("GET", pin, 200)).json()["content"]["classification"] == "synthetic"
        await protected("GET", path, 403, roles=[EDITOR])
        await protected("GET", audio, 403, sub="other")
        await dataset_api(
            "PUT",
            audio,
            403,
            wav(),
            media="audio/wav",
            etag=staged.headers["etag"],
            roles=[EDITOR, ADMIN],
        )
        denied = await protected("POST", pin[:-3], 422, DATA, etag=raised.headers["etag"])
        assert denied.json()["code"] == "classification_downgrade"
        attempts = [e["outcome"] for e in audit.events.values() if e["action"] == "classification"]
        assert attempts == ["success", "denied"]
        copy = copy_of(saved, case)
        for target, status in [(DATA, 422), (REAL, 201)]:
            body = {**target, "cases": [copy]}
            await protected("POST", "/v1/datasets", 403, body, roles=[EDITOR])
            response = await protected("POST", "/v1/datasets", status, body)
            if status == 422:
                assert response.json()["code"] == "classification_downgrade"
            reads = [
                e
                for e in audit.events.values()
                if e["action"] == "read"
                and e["correlationId"] == response.headers["x-correlation-id"]
            ]
            assert len(reads) == 1 and reads[0]["entityId"] == saved.json()["id"]
        private = await protected("POST", "/v1/drafts", 201, {"kind": "datasets", "changes": DATA})
        await protected(
            "POST", private.headers["location"] + "/cases", 422, copy, etag=private.headers["etag"]
        )

    asyncio.run(run())


def test_source_owner_binds_reference_time_digest_and_classification(
    real_settings, cosmos, records, audit, clock, assertion, blob, catalogue, signing_key
):
    async def run():
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        settings = replace(
            real_settings, source_owners={"chat": ("conversations", key.public_key())}
        )
        send = sender(
            create_app(settings, cosmos, records, audit, clock.now, blob=blob, catalogue=catalogue),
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
            "classification": "real",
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
                failed = await send("POST", "/v1/datasets", 422, {**REAL, "cases": [case]})
                assert failed.json()["code"] == "unverified_origin"
        for bad in [
            signed(claims, signing_key),
            signed({**claims, "exp": now}),
            signed({**claims, "firstStoredAt": (clock.now() + timedelta(seconds=1)).isoformat()}),
        ]:
            await send("POST", "/v1/datasets", 422, {**REAL, "cases": [{**TEXT, "origin": bad}]})
        case = {**TEXT, "origin": origin}
        await send("POST", "/v1/datasets", 422, {**DATA, "cases": [case]})
        await send("POST", "/v1/datasets", 422, {**REAL, "cases": [{**case, "name": "changed"}]})
        assert not blob.objects
        saved = await send("POST", "/v1/datasets", 201, {**REAL, "cases": [case]})
        path = saved.headers["location"]
        case_id = (await send("GET", path, 200, roles=[READER])).json()["content"]["cases"][0]
        detail = await send("GET", path + "/cases/" + case_id, 200, roles=[READER])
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
            "POST", "/v1/drafts", 201, {"kind": "datasets", "changes": REAL}, roles=owner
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
