"""Exporting and importing a version over the API: who may, what refuses it, and its record."""

import copy
import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from management_app.adapters.configuration_repository import GuardedConfigurationRepository
from management_app.services.configuration_validation import ConversationLimits
from management_app.services.release_approval import ApprovalPolicy
from management_app.services.version_file import digest
from tests.conftest import with_console_server
from tests.contract.test_drafts import ORIGIN, command, draft_host, headers, publish
from tests.contract.test_drafts import draft_access as draft_access
from tests.contract.test_drafts import draft_api as draft_api
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key

DRAFT = "/draft/v1"
EXPORT, IMPORT = DRAFT + "/export", DRAFT + "/import"
NOTE = "Synthetic reason"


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


def file_of(client, auth, revision):
    return export(client, auth, revision).json()["file"]


def edited(text, change):
    """The file with a change and a checksum that fits."""
    file = json.loads(text)
    change(file)
    del file["checksum"]
    return json.dumps(file | {"checksum": digest(file)})


def settings_of(text, **values):
    return edited(
        text,
        lambda file: file["configuration"].setdefault("conversationSettings", {}).update(values),
    )


def check(client, auth, text):
    return client.put(IMPORT, headers=auth, json={"file": text})


def confirm(client, auth, text, checked, **fields):
    shown = {key: checked[key] for key in ("result", "version", "operation", "liveEtag")}
    body = {"file": text, "replace": checked["draft"]} | shown | fields
    return client.put(IMPORT, headers=auth, json=body)


def state(access, sink):
    """Everything stored, apart from the record of an export."""
    audit = {
        key: item
        for key, item in sink.documents.items()
        if item["action"] != "configuration.export"
    }
    return copy.deepcopy((access.authority.container.items, audit))


def imports(sink):
    return [item for item in sink.documents.values() if item["action"] == "draft.import"]


def test_a_check_compares_with_live_and_stores_nothing(draft_api):
    client, access, sink = draft_api
    auth = headers(access)
    first = live_id(client, auth)
    second = published(client, auth, {"idleTimeoutSeconds": 45}, note=NOTE)
    live, older = file_of(client, auth, second), file_of(client, auth, first)
    before = state(access, sink)
    answer = check(client, auth, live)
    assert (answer.status_code, answer.headers["Cache-Control"]) == (200, "private, no-store")
    body = answer.json()
    assert body.keys() == {
        "environment",
        "revisionNumber",
        "note",
        "changedByHand",
        "changes",
        "missing",
        "environmentValues",
        "blockers",
        "draft",
        "result",
        "version",
        "operation",
        "liveEtag",
    }
    assert (body["environment"], body["revisionNumber"], body["note"]) == ("INT", 2, NOTE)
    assert body["changes"] == body["missing"] == body["environmentValues"] == body["blockers"] == []
    assert body["draft"] is False and body["changedByHand"] is False
    other = check(client, auth, older).json()
    (change,) = other["changes"]
    # The list of a draft: one change per item, with the lines that the page shows.
    assert change["key"] == "Channel:conversationSettings:idleTimeoutSeconds"
    lines = [(line["kind"], line["text"]) for line in change["lines"]]
    assert lines == [("removed", "45 s"), ("added", "Default")]
    assert (other["note"], other["revisionNumber"]) == ("", 1)
    hand = check(client, auth, live.replace('Seconds": 45', 'Seconds": 46')).json()
    assert hand["changedByHand"] is True and len(hand["changes"]) == 1
    assert state(access, sink) == before
    # Nothing would change, so there is nothing to store either.
    assert confirm(client, auth, live, body).status_code == 422
    assert state(access, sink) == before


def test_a_confirmed_file_becomes_my_draft_and_nothing_else_changes(draft_api, caplog):
    client, access, sink = draft_api
    auth, colleague = headers(access), headers(access, 1)
    first = live_id(client, auth)
    second = published(client, auth, {"idleTimeoutSeconds": 45}, note=NOTE)
    text = settings_of(file_of(client, auth, second), voiceInstructions=["Imported", "voice"])
    view = client.get(DRAFT, headers=colleague).json()
    theirs = command(view, conversationSettings={"idleTimeoutSeconds": 30})
    assert client.put(DRAFT, headers=colleague, json=theirs).status_code == 200
    saved = client.get(DRAFT, headers=colleague).json()["graph"]

    checked = check(client, auth, text).json()
    # The editor reads the result for some minutes.
    access.authority.advance(180)
    answer = confirm(client, auth, text, checked)
    assert answer.status_code == 200, answer.text
    # Only a record that is still to be delivered is announced.
    assert "X-Audit-Status" not in answer.headers
    draft = client.get(DRAFT, headers=auth).json()
    assert draft["graph"]["conversationSettings"]["voiceInstructions"] == "Imported\nvoice"
    assert [item["key"] for item in draft["changes"]] == [
        item["key"] for item in checked["changes"]
    ]
    assert live_id(client, auth) == second
    assert client.get(DRAFT, headers=colleague).json()["graph"] == saved
    # The same operation sent twice doesn't store twice.
    assert confirm(client, auth, text, checked).status_code == 409

    # Another file replaces the whole draft, but only when the editor agreed.
    older = file_of(client, auth, first)
    again = check(client, auth, older).json()
    assert again["draft"] is True
    before = state(access, sink)
    assert confirm(client, auth, older, again, replace=False).status_code == 409
    assert state(access, sink) == before
    assert confirm(client, auth, older, again).status_code == 200
    settings = client.get(DRAFT, headers=auth).json()["graph"].get("conversationSettings", {})
    assert "voiceInstructions" not in settings and "idleTimeoutSeconds" not in settings
    review = client.get(DRAFT + "/review", headers=auth).json()
    assert publish(client, auth, review).status_code == 200

    stored = imports(sink)
    assert len(stored) == 2
    assert {item["actor_ref"] for item in stored} == {access.authority.owners[0].actor_id}
    for private in ("Imported", NOTE, "allegro-int"):
        assert private not in json.dumps(stored) and private not in caplog.text


def test_the_editor_who_imports_a_server_from_the_console_allows_its_tools(
    draft_api, configuration_graph
):
    client, access, _sink = draft_api
    auth, colleague = headers(access), headers(access, 1)
    before = file_of(client, auth, live_id(client, auth))

    def publish_draft(person):
        review = client.get(DRAFT + "/review", headers=person).json()
        assert publish(client, person, review).status_code == 200
        return live_id(client, person)

    view = client.get(DRAFT, headers=colleague).json()
    graph = {"graph": with_console_server(configuration_graph)}
    graph["graph"] = {
        name: graph["graph"][name] for name in graph["graph"] if name in view["graph"]
    }
    graph["graph"].pop("conversationSettings", None)
    assert client.put(DRAFT, headers=colleague, json=command(view, **graph)).status_code == 200
    text = file_of(client, auth, publish_draft(colleague))
    assert "allowedBy" not in text and access.authority.owners[1].actor_id not in text
    # Live has the server: nothing changes, and it keeps who allowed it.
    assert check(client, auth, text).json()["changes"] == []

    without = check(client, colleague, before).json()
    assert confirm(client, colleague, before, without).status_code == 200
    publish_draft(colleague)
    checked = check(client, auth, text).json()
    assert checked["missing"] == checked["blockers"] == [] and checked["changedByHand"] is False
    assert access.authority.owners[0].actor_id in str(checked["changes"])
    assert "2000-01-01" not in str(checked["changes"])
    assert confirm(client, auth, text, checked).status_code == 200
    (server,) = client.get(DRAFT, headers=auth).json()["graph"]["mcpConnections"]
    record = server["reviewedCapabilityCatalog"][0]["allowed"]
    assert record["allowedBy"] == access.authority.owners[0].actor_id
    assert record["allowedAt"] > "2027"


def test_a_result_that_would_differ_now_is_a_conflict(draft_api, validator):
    client, access, sink = draft_api
    auth, colleague = headers(access), headers(access, 1)
    text = settings_of(file_of(client, auth, live_id(client, auth)), voice="marin")
    limits = [ConversationLimits({"marin": "English"}, 1024)]
    validator.conversation_limits = lambda: limits[0]
    checked = check(client, auth, text).json()
    assert checked["missing"] == [] and len(checked["changes"]) == 1

    def refused(file=text, shown=checked, **fields):
        before = state(access, sink)
        assert confirm(client, auth, file, shown, **fields).status_code == 409
        assert state(access, sink) == before

    refused(settings_of(text, idleTimeoutSeconds=45))
    refused(result="0" * 64)
    refused(replace=True)
    refused(liveEtag='"other"')
    limits[0] = ConversationLimits({"cedar": "German"}, 1024)
    refused()
    limits[0] = ConversationLimits({"marin": "English"}, 1024)
    # My draft changed meanwhile in another tab.
    view = client.get(DRAFT, headers=auth).json()
    mine = command(view, conversationSettings={"idleTimeoutSeconds": 30})
    assert client.put(DRAFT, headers=auth, json=mine).status_code == 200
    refused()
    refused(replace=True)
    # Live changed meanwhile.
    shown = check(client, auth, text).json()
    published(client, colleague, {"idleTimeoutSeconds": 50})
    refused(shown=shown)


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (lambda text: text[:-20], "file_damaged"),
        (lambda text: "", "file_damaged"),
        (lambda text: text.replace('"formatVersion": 1', '"formatVersion": 2'), "file_newer"),
        (lambda text: text + " " * (2 * 1024 * 1024), "configuration_too_large"),
        (
            lambda text: settings_of(text, voiceInstructions=["Private", "text"], other=1),
            "file_damaged",
        ),
    ],
)
def test_a_refused_file_has_its_reason_and_changes_nothing(draft_api, caplog, change, code):
    client, access, sink = draft_api
    auth = headers(access)
    text = change(file_of(client, auth, live_id(client, auth)))
    before = state(access, sink)
    answer = check(client, auth, text)
    assert answer.status_code == (413 if code == "configuration_too_large" else 422)
    assert answer.json()["code"] == code
    assert "Private" not in answer.text and "Private" not in caplog.text
    assert state(access, sink) == before


@pytest.mark.parametrize("place", ["prompt", "note"])
def test_a_secret_in_a_file_is_refused_without_showing_it(draft_api, caplog, place):
    client, access, sink = draft_api
    auth = headers(access)
    address = "https://fixture-user:" + uuid4().hex + "@example.invalid/"

    def change(file):
        if place == "prompt":
            file["configuration"]["agents"][0]["prompt"] = ["Use", address]
        else:
            file["releaseNote"] = [address]

    text = edited(file_of(client, auth, live_id(client, auth)), change)
    answer = check(client, auth, text)
    assert answer.status_code == 422
    assert answer.json()["code"] == "credential_literal_prohibited"
    assert "fixture-user" not in answer.text and "fixture-user" not in caplog.text
    assert not imports(sink)


def test_a_rule_of_a_publish_is_named_and_blocks_the_file(draft_api):
    client, access, sink = draft_api
    auth = headers(access)

    def change(file):
        file["configuration"]["agents"][0]["prompt"] = [" "]

    text = edited(file_of(client, auth, live_id(client, auth)), change)
    answer = check(client, auth, text)
    assert answer.status_code == 200, answer.text
    (sentence,) = answer.json()["blockers"]
    assert "prompt" in sentence
    assert confirm(client, auth, text, answer.json()).status_code == 422
    assert not imports(sink)


def test_voices_that_are_not_known_yet_make_the_check_impossible(draft_api):
    client, access, _sink = draft_api
    auth = headers(access)
    text = file_of(client, auth, live_id(client, auth))
    assert check(client, auth, text).status_code == 200
    assert check(client, auth, settings_of(text, voice="marin")).status_code == 503


def test_only_an_editor_imports_also_when_the_role_ends_meanwhile(draft_api, monkeypatch):
    client, access, sink = draft_api
    auth = headers(access)
    text = file_of(client, auth, live_id(client, auth))
    text = settings_of(text, idleTimeoutSeconds=45)
    checked = check(client, auth, text).json()
    before = state(access, sink)
    huge = text + " " * (7 * 1024 * 1024)
    assert check(client, auth, huge).status_code == 413
    for other in (
        {"Origin": auth["Origin"]},
        auth | {"Origin": "https://else.example"},
        {key: value for key, value in auth.items() if key != "X-CSRF-Token"},
    ):
        # Refused before the body is read.
        for body in (text, huge):
            assert check(client, other, body).status_code in (401, 403)
            assert confirm(client, other, body, checked).status_code in (401, 403)
    assert state(access, sink) == before

    import management_app.services.drafts as drafts

    original = drafts.read

    def revoke_then_read(data):
        access.authority.revoke(access.authority.owners[0])
        return original(data)

    monkeypatch.setattr(drafts, "read", revoke_then_read)
    answer = confirm(client, auth, text, checked)
    assert answer.status_code in (401, 403) and not imports(sink)


def test_a_role_that_ends_during_the_comparison_shows_nothing_of_live(draft_api, monkeypatch):
    client, access, _sink = draft_api
    auth = headers(access)
    text = settings_of(file_of(client, auth, live_id(client, auth)), idleTimeoutSeconds=45)

    import management_app.services.drafts as drafts

    original = drafts.compare_items

    def revoke_then_compare(*graphs):
        access.authority.revoke(access.authority.owners[0])
        return original(*graphs)

    monkeypatch.setattr(drafts, "compare_items", revoke_then_compare)
    answer = check(client, auth, text)
    assert answer.status_code in (401, 403) and "changes" not in answer.json()


def test_an_import_command_has_exactly_its_fields(draft_api):
    client, access, sink = draft_api
    auth = headers(access)
    text = settings_of(file_of(client, auth, live_id(client, auth)), idleTimeoutSeconds=45)
    checked = check(client, auth, text).json()
    for body in ({}, {"file": 1}, {"file": text, "name": "x.json"}, {"result": "x"}):
        assert client.put(IMPORT, headers=auth, json=body).status_code == 422
    assert confirm(client, auth, text, checked, replace="no").status_code == 422
    assert confirm(client, auth, text, checked, action="import").status_code == 422
    # The general command can't import.
    view = command(client.get(DRAFT, headers=auth).json(), action="import")
    shown = {"file": text, "result": checked["result"], "replace": False}
    assert client.put(DRAFT, headers=auth, json=view | shown).status_code == 422
    assert client.put(IMPORT + "?a=b", headers=auth, json={"file": text}).status_code == 403
    assert not imports(sink)


@pytest.mark.parametrize("same", [True, False])
def test_an_import_always_ends_a_request_for_a_review(
    draft_access, configuration_graph, validator, same
):
    approval = ApprovalPolicy(required=True, role="Configuration.Approver")
    app, sink, harness = draft_host(
        draft_access, configuration_graph, validator, expect_pending=False, approval=approval
    )
    with TestClient(app, base_url=ORIGIN) as client:
        auth = headers(draft_access)
        text = file_of(client, auth, live_id(client, auth))
        text = settings_of(text, idleTimeoutSeconds=45)
        assert confirm(client, auth, text, check(client, auth, text).json()).status_code == 200
        review = client.get(DRAFT + "/review", headers=auth).json()
        asked = client.put(DRAFT, headers=auth, json=command(review, action="request-review"))
        assert asked.status_code == 200, asked.text
        if not same:
            text = settings_of(text, idleTimeoutSeconds=50)
        assert confirm(client, auth, text, check(client, auth, text).json()).status_code == 200
        review = client.get(DRAFT + "/review", headers=auth).json()
        assert review["approval"]["state"] == "ended"
        actions = [item["action"] for item in sink.documents.values()]
        assert actions.count("draft.import") == 2 and "draft.approval_ended" in actions
    harness.verify()


def test_an_import_is_recorded_later_when_the_audit_log_is_away(draft_api):
    client, access, sink = draft_api
    auth = headers(access)
    text = settings_of(file_of(client, auth, live_id(client, auth)), idleTimeoutSeconds=45)
    checked = check(client, auth, text).json()
    sink.offline = True
    answer = confirm(client, auth, text, checked)
    assert (answer.status_code, answer.headers["X-Audit-Status"]) == (200, "pending")
    assert not imports(sink)
    sink.offline = False
    assert client.get(DRAFT, headers=auth).status_code == 200
    assert len(imports(sink)) == 1
