"""Exporting a version over the API: who gets a file, what refuses it, and its record."""

import copy
import json
from uuid import uuid4

import pytest

from management_app.adapters.configuration_repository import GuardedConfigurationRepository
from tests.contract.test_drafts import command, headers, publish
from tests.contract.test_drafts import draft_access as draft_access
from tests.contract.test_drafts import draft_api as draft_api
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key

DRAFT = "/draft/v1"
EXPORT = DRAFT + "/export"


def live_id(client, auth):
    return client.get(DRAFT, headers=auth).json()["base"]


def export(client, auth, revision):
    return client.get(EXPORT, headers=auth, params={"revision": revision})


def published(client, auth, settings, **fields):
    """Publish new settings and return the ID of the version."""
    view = client.get(DRAFT, headers=auth).json()
    saved = client.put(DRAFT, headers=auth, json=command(view, conversationSettings=settings))
    assert saved.status_code == 200, saved.text
    review = client.get(DRAFT + "/review", headers=auth).json()
    answer = publish(client, auth, review, **fields)
    assert answer.status_code == 200, answer.text
    return live_id(client, auth)


def records(sink):
    return [item for item in sink.documents.values() if item["action"] == "configuration.export"]


def test_an_editor_gets_the_file_and_the_audit_names_only_the_version(draft_api, caplog):
    client, access, sink = draft_api
    auth, colleague = headers(access), headers(access, 1)
    first = live_id(client, auth)
    second = published(client, auth, {"idleTimeoutSeconds": 45}, note="Synthetic reason")
    answer = export(client, auth, second)
    assert (answer.status_code, answer.headers["Cache-Control"]) == (200, "private, no-store")
    body = answer.json()
    assert body.keys() == {"name", "file"} and body["name"] == "allegro-int-r2.json"
    file = json.loads(body["file"])
    assert (file["environment"], file["revisionNumber"]) == ("INT", 2)
    assert file["releaseNote"] == ["Synthetic reason"]
    # The same bytes again, also for another person.
    assert export(client, auth, second).json() == body == export(client, colleague, second).json()
    assert export(client, auth, first).json()["name"] == "allegro-int-r1.json"

    stored = records(sink)
    assert [item["revision_id"] for item in stored] == [second, second, second, first]
    owners = [person.actor_id for person in access.authority.owners]
    assert [item["actor_ref"] for item in stored] == [owners[0], owners[0], owners[1], owners[0]]
    assert {(item["outcome"], item["reason_code"]) for item in stored} == {
        ("success", "version_exported")
    }
    assert all(item["ttl"] == 86400 for item in stored)
    for private in ("Synthetic reason", "allegro-int", "Synthetic approved prompt"):
        assert private not in json.dumps(stored) and private not in caplog.text


def test_only_an_editor_gets_a_file_also_when_the_role_ends_meanwhile(draft_api, monkeypatch):
    client, access, sink = draft_api
    auth = headers(access)
    revision = live_id(client, auth)
    assert export(client, {"Origin": auth["Origin"]}, revision).status_code in (401, 403)
    assert export(client, auth | {"Origin": "https://else.example"}, revision).status_code == 403
    assert not records(sink)

    create = type(sink).create_item

    async def revoke_then_create(self, *, body, retry_write):
        if body["action"] == "configuration.export":
            access.authority.revoke(access.authority.owners[0])
        return await create(self, body=body, retry_write=retry_write)

    monkeypatch.setattr(type(sink), "create_item", revoke_then_create)
    refused = export(client, auth, revision)
    assert refused.status_code in (401, 403) and "agents" not in refused.text
    # A record without a file is possible, a file without a record isn't.
    assert len(records(sink)) == 1
    assert export(client, auth, revision).status_code in (401, 403)
    assert len(records(sink)) == 1


def test_an_unknown_version_gives_no_file(draft_api):
    client, access, sink = draft_api
    auth = headers(access)
    revision = live_id(client, auth)
    for wrong in ("revision-" + "0" * 32, "active", "../active", ""):
        assert export(client, auth, wrong).status_code == 422
    for query in ("", f"revision={revision}&revision={revision}"):
        assert client.get(f"{EXPORT}?{query}", headers=auth).status_code == 422
    assert client.get(f"{EXPORT}?revision={revision}&a=b", headers=auth).status_code == 403
    assert not records(sink)


@pytest.mark.parametrize("place", ["prompt", "note"])
def test_a_secret_that_the_check_finds_today_stops_the_file(draft_api, monkeypatch, caplog, place):
    client, access, sink = draft_api
    auth = headers(access)
    revision = live_id(client, auth)
    original = GuardedConfigurationRepository.read_revision
    address = "https://fixture-user:" + uuid4().hex + "@example.invalid/"

    async def older(self, identifier):
        # As stored before the check knew this rule.
        document = copy.deepcopy(await original(self, identifier))
        if place == "prompt":
            document["agents"][0]["prompt"] = f"Use\n{address}"
        else:
            document.setdefault("publication", {})["releaseNote"] = address
        return document

    monkeypatch.setattr(GuardedConfigurationRepository, "read_revision", older)
    refused = export(client, auth, revision)
    assert refused.status_code == 422
    assert refused.json()["code"] == "credential_literal_prohibited"
    assert (
        "fixture-user" not in refused.text
        and "fixture-user" not in caplog.text
        and not records(sink)
    )


def test_a_file_above_the_limit_and_a_missing_audit_give_no_file(draft_api, monkeypatch):
    client, access, sink = draft_api
    auth = headers(access)
    revision = live_id(client, auth)
    size = len(export(client, auth, revision).json()["file"].encode())
    with monkeypatch.context() as patch:
        patch.setattr("management_app.services.drafts.FILE_LIMIT", size - 1)
        assert export(client, auth, revision).status_code == 413
        patch.setattr("management_app.services.drafts.FILE_LIMIT", size)
        assert export(client, auth, revision).status_code == 200
    sink.offline = True
    refused = export(client, auth, revision)
    sink.offline = False
    assert refused.status_code == 503 and "file" not in refused.json()
    assert len(records(sink)) == 2
