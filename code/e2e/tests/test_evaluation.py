"""Management's signed human session against evaluation with synthetic stores only."""

import asyncio
import time

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from doubles import Audit, Blob, Cosmos
from evaluation.api import create_app
from evaluation.datasets import Catalogue
from evaluation.settings import EDITOR, Settings
from fastapi import Request
from management_app.adapters.evaluation import EvaluationError
from management_app.fingerprint import fingerprint_of
from management_app.live import build_live_management
from management_app.security import COOKIE, Principal
from management_app.settings import Settings as ManagementSettings
from samples import DATA, FRESH, PCM, VOICE, wav

from tests import doubles
from tests.test_live_journey import (
    MANAGEMENT_ORIGIN,
    TENANT,
    Credential,
    identity_keys,
    load,
    management_environment,
)

ENDPOINT = "https://evaluation.example.invalid"


def browser(identity, role):
    ticket = identity.sessions.issue(Principal("human", TENANT, int(time.time()) + 3600, (role,)))
    return Request(
        {
            "type": "http",
            "scheme": "https",
            "method": "POST",
            "headers": [
                (b"cookie", f"{COOKIE}={ticket.cookie}".encode()),
                (b"origin", MANAGEMENT_ORIGIN.encode()),
                (b"x-csrf-token", ticket.csrf.encode()),
            ],
        }
    )


def test_signed_draft_replay_publication_and_filtered_tester_reads(monkeypatch):
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    values = management_environment() | {
        "CALLER_MANAGER_ROLE": EDITOR,
        "CALLER_EVALUATION_ENDPOINT": ENDPOINT,
        "CALLER_EVALUATION_KEY_ID": "evaluation",
        "CALLER_EVALUATION_KEY_PEM": private.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ).decode(),
    }
    values["CALLER_REVIEWED_FINGERPRINT"] = fingerprint_of(values)
    settings = load(monkeypatch, values, ManagementSettings)
    control, blob = Cosmos(), Blob()
    provider = create_app(
        Settings(
            "test",
            TENANT,
            MANAGEMENT_ORIGIN,
            ENDPOINT,
            "Caller.Tester",
            {"evaluation": private.public_key()},
        ),
        control,
        Cosmos(),
        Audit(),
        blob=blob,
        catalogue=Catalogue("synthetic", frozenset({"hours"}), frozenset({("agent", "shop")})),
    )

    async def run():
        management = await build_live_management(
            settings,
            credential_factory=lambda **kwargs: Credential({}),
            cosmos_factory=lambda *args, **kwargs: doubles.Cosmos(
                {
                    "configuration": doubles.ConfigurationStore(),
                    "configuration-audit": doubles.AuditStore(),
                }
            ),
            http=identity_keys(),
            evaluation_transport=httpx.ASGITransport(app=provider),
            test_transport=httpx.MockTransport(lambda _: pytest.fail("runtime request")),
        )
        state = management.api.state
        client = state.evaluation
        editor = browser(state.management_identity, EDITOR)
        tester = browser(state.management_identity, "Caller.Tester")
        datasets = {"kind": "datasets"}
        draft = await client.call(
            editor, "createDraft", body={**datasets, "changes": DATA}, key="draft"
        )
        draft_id = draft.body["draftId"]
        staging = {"draftId": draft_id}

        async def upload():
            return await client.allocate_audio(
                editor,
                draft_id,
                draft.etag,
                FRESH["origin"],
                wav(),
                allocation_key="allocate",
                upload_key="upload",
            )

        case, revision = await upload()
        assert await upload() == (case, revision)
        assert len(blob.objects) == 1
        edited = await client.call(
            editor,
            "stageCase",
            path={**staging, "caseId": case},
            body=VOICE,
            etag=revision,
            key="edit",
        )
        saved = await client.call(
            editor, "publishDraft", path=staging, etag=edited.etag, key="publish"
        )
        case_path = {"id": saved.body["id"], "v": "v1", "caseId": case}
        assert (await client.call(tester, "playAudio", path=case_path)).body == PCM
        assert (await client.call(tester, "getCase", path=case_path)).body["status"] == "active"
        with pytest.raises(EvaluationError, match="permission_denied"):
            await client.call(tester, "createAsset", path=datasets, body=DATA, key="denied")
        with pytest.raises(EvaluationError, match="real_data_disabled"):
            await client.call(
                editor,
                "createAsset",
                path=datasets,
                body=DATA | {"source": "recorded_calls"},
                key="restricted",
            )
        # Mark an invented record as legacy restricted state without ingesting real content.
        hidden = await client.call(editor, "createAsset", path=datasets, body=DATA, key="other")
        control.records[TENANT, "head:datasets:" + hidden.body["id"]]["policy"] = "real"
        counts = (await client.call(tester, "getCounts")).body
        page = (await client.call(tester, "listAssets", path=datasets, limit=1)).body
        assert counts == page["counts"] == {"datasets": 1, "judges": 0, "callers": 0}
        assert page["total"] == 1 and page["nextCursor"] is None
        assert page["items"][0]["id"] == saved.body["id"]
        assert page["items"][0]["pinnable"] is True
        with pytest.raises(EvaluationError, match="real_data_disabled"):
            await client.call(tester, "getLatest", path={**datasets, "id": hidden.body["id"]})

    asyncio.run(run())
