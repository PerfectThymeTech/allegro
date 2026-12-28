"""Reading drafts: who may read which draft, what they see, and that reading changes nothing."""

import copy
import json
from dataclasses import replace

import pytest
from fastapi import HTTPException

from management_app.adapters import draft_reader, draft_repository
from management_app.adapters.configuration_repository import (
    COMMAND_PREFIX,
    GuardedConfigurationRepository,
)
from management_app.adapters.draft_reader import DraftReader
from management_app.security import COOKIE
from management_app.services import draft_review
from tests.contract.test_drafts import MEMORY_ONLY, command, draft_host, headers, publish
from tests.contract.test_drafts import draft_access as draft_access
from tests.contract.test_drafts import draft_api as draft_api
from tests.unit.test_security import ORIGIN
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key

PATH = "/draft/v1"
LIST = PATH + "/drafts"
PROMPT = "Private unpublished prompt"
NAMES = ("Ada Synthetic", "Ben Synthetic")
AGENT = "Agent:agents:agent-welcome"
IDLE = "Channel:conversationSettings:idleTimeoutSeconds"


@pytest.fixture
def host(draft_api):
    client, access, _ = draft_api
    environment = access.authority
    environment.owners = tuple(
        replace(owner, display_name=name)
        for owner, name in zip(environment.owners, NAMES, strict=True)
    )
    return client, access, headers(access), headers(access, 1)


def save(client, auth, **section):
    view = client.get(PATH, headers=auth).json()
    response = client.put(PATH, headers=auth, json=command(view, **section))
    assert response.status_code == 200
    return response.json()


def edited(client, auth, **fields):
    """The caller's graph section with new values for the first agent."""
    graph = client.get(PATH, headers=auth).json()["graph"]
    graph.pop("conversationSettings", None)
    graph["agents"][0] |= fields
    assert graph["agents"][0]["agentId"] == AGENT.rsplit(":", 1)[1]
    return graph


def drafts(client, auth):
    response = client.get(LIST, headers=auth)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"
    return response.json()["drafts"]


def read(client, auth, draft_id, query=""):
    response = client.get(f"{LIST}/{draft_id}{query}", headers=auth)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"
    return response.json()


def discard(client, auth):
    view = client.get(PATH, headers=auth).json()
    body = command(view, action="discard", target="all", confirm="all")
    return client.put(PATH, headers=auth, json=body)


def during_scan(monkeypatch, scan, event):
    """Let `event` happen when a scan of the reader ends; returns what each scan found."""
    original = getattr(DraftReader, scan)
    results = []

    async def interrupted(self, *args):
        results.append(await original(self, *args))
        event()
        return results[-1]

    monkeypatch.setattr(DraftReader, scan, interrupted)
    return results


def principal_headers(access, **fields):
    principal = replace(access.authority.owners[0], **fields)
    ticket = access.identity.sessions.issue(principal)
    return {"Cookie": f"{COOKIE}={ticket.cookie}", "Origin": ORIGIN}


def test_every_editor_reads_every_draft_and_only_their_own_is_theirs(host):
    client, access, ada, ben = host
    assert drafts(client, ada) == []
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    access.authority.advance(60)
    save(client, ben, conversationSettings={"idleTimeoutSeconds": 45})

    mine, other = drafts(client, ada)
    assert mine | {"id": ""} == {
        "id": "",
        "mine": True,
        "author": NAMES[0],
        "items": 1,
        "savedAt": "2030-01-01T00:00:00Z",
    }
    assert (other["mine"], other["author"]) == (False, NAMES[1])
    assert other["savedAt"] == "2030-01-01T00:01:00Z"
    assert [row["author"] for row in drafts(client, ben)] == [NAMES[1], NAMES[0]]

    for auth, own in ((ada, True), (ben, False)):
        response = client.get(f"{LIST}/{mine['id']}", headers=auth)
        body = response.json()
        assert body["state"] == "open" and body["draft"] == mine | {"mine": own}
        assert (body["base"], body["live"], body["outdated"]) == (1, 1, False)
        [change] = body["changes"]
        assert (change["key"], change["kind"], change["summary"]) == (AGENT, "Agent", "Changed")
        assert change["overlap"] is False and body["overlapUnavailable"] is False
        assert change["lines"][0]["text"] == "Prompt"
        assert {"kind": "added", "old": None, "new": 1, "text": PROMPT} in change["lines"]
        assert change["added"] == sum(line["kind"] == "added" for line in change["lines"])
        assert body["history"] == [{"action": "Saved", "at": "2030-01-01T00:00:00Z"}]
        assert body["more"] is False
        stored = access.authority.container.items
        secrets = [owner.actor_id for owner in access.authority.owners]
        for item in stored.values():
            if item.get("kind") == "draft-v1":
                secrets += [item["owner"], item["namespace"], item["_etag"].strip('"')]
        assert not any(secret in response.text for secret in secrets)
        assert not {"version", "operation", "liveEtag"} & body.keys()


def test_an_item_with_several_changed_fields_is_one_change(host):
    client, _, ada, _ = host
    graph = edited(client, ada, prompt=PROMPT)
    name = graph["agents"][0]["name"]
    graph["agents"][0]["name"] = name + " · Night"
    save(client, ada, graph=graph)
    [change] = read(client, ada, drafts(client, ada)[0]["id"])["changes"]
    assert change["title"] == name + " · Night"
    assert {"Name", "Prompt"} == {line["text"] for line in change["lines"] if line["kind"] == "gap"}


@pytest.mark.parametrize("live_prompt", [None, "Colleague prompt"], ids=["independent", "conflict"])
def test_changes_compare_the_drafts_own_items_with_live_now(host, live_prompt):
    client, _, ada, ben = host
    settings = {"idleTimeoutSeconds": 45, "voiceInstructions": "Draft voice"}
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    save(client, ada, conversationSettings=settings)
    draft = drafts(client, ada)[0]["id"]
    fields = {"name": "Renamed by colleague"}
    if live_prompt is not None:
        fields["prompt"] = live_prompt
    # A colleague publishes one matching value, an unrelated setting, and edits the same agent.
    save(client, ben, graph=edited(client, ben, **fields))
    save(client, ben, conversationSettings={"idleTimeoutSeconds": 45, "maxOutputTokens": 800})
    review = client.get(PATH + "/review", headers=ben).json()
    assert publish(client, ben, review).status_code == 200

    body = read(client, ada, draft)
    assert (body["base"], body["live"], body["outdated"]) == (1, 2, True)
    agent, voice = body["changes"]
    assert (agent["key"], agent["title"]) == (AGENT, fields["name"])
    assert [line["text"] for line in agent["lines"] if line["kind"] == "gap"] == ["Prompt"]
    assert [line["text"] for line in agent["lines"] if line["kind"] == "added"] == [PROMPT]
    if live_prompt is not None:
        removed = [line["text"] for line in agent["lines"] if line["kind"] == "removed"]
        assert removed == [live_prompt]
    assert voice["title"] == "Voice instructions"
    assert body["draft"]["items"] == 3


def test_an_item_changed_in_two_drafts_is_marked_without_a_name(host, monkeypatch):
    client, _, ada, ben = host
    save(
        client,
        ada,
        conversationSettings={"idleTimeoutSeconds": 45, "voiceInstructions": "Draft voice"},
    )
    save(client, ben, conversationSettings={"idleTimeoutSeconds": 50})
    draft = drafts(client, ada)[0]["id"]
    for auth in (ada, ben):
        body = read(client, auth, draft)
        assert {c["key"]: c["overlap"] for c in body["changes"]} == {
            IDLE: True,
            "Channel:conversationSettings:voiceInstructions": False,
        }
        assert NAMES[1] not in json.dumps(body)

    def overlap_unavailable(*args):
        raise TimeoutError("draft_overlap_unavailable")

    monkeypatch.setattr(draft_repository.DraftRepository, "overlapping", overlap_unavailable)
    body = read(client, ada, draft)
    assert body["overlapUnavailable"] is True and len(body["changes"]) == 2


@MEMORY_ONLY
def test_draft_list_returns_unavailable_instead_of_partial_results_at_scan_limit(host, monkeypatch):
    client, _, ada, _ = host
    save(client, ada, conversationSettings={"idleTimeoutSeconds": 45})
    assert len(drafts(client, ada)) == 1

    monkeypatch.setattr(draft_repository, "OVERLAP_SCAN_LIMIT", 1)

    response = client.get(LIST, headers=ada)
    assert response.status_code == 503 and "drafts" not in response.json()


@MEMORY_ONLY
def test_draft_history_returns_unavailable_at_its_own_scan_limit(host, monkeypatch):
    client, access, ada, _ = host
    save(client, ada, conversationSettings={"idleTimeoutSeconds": 45})
    access.authority.advance(1)
    save(client, ada, conversationSettings={"idleTimeoutSeconds": 46})
    draft = drafts(client, ada)[0]["id"]
    assert len(read(client, ada, draft, "?history=20")["history"]) == 2
    history = DraftReader.history

    def limited_history(self, scope, draft_id):
        # Allow the preliminary draft lookup to finish before limiting the command scan.
        monkeypatch.setattr(draft_repository, "OVERLAP_SCAN_LIMIT", 1)
        return history(self, scope, draft_id)

    monkeypatch.setattr(DraftReader, "history", limited_history)

    response = client.get(f"{LIST}/{draft}?history=20", headers=ada)
    assert response.status_code == 503 and "history" not in response.json()


@pytest.mark.parametrize("finish", ["publish", "discard", "revert"])
def test_an_ended_draft_returns_only_how_it_ended(host, finish):
    client, _, ada, ben = host
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    draft = drafts(client, ada)[0]["id"]
    view = client.get(PATH + "/review", headers=ada).json()
    if finish == "publish":
        assert publish(client, ada, view).status_code == 200
    elif finish == "discard":
        assert discard(client, ada).status_code == 200
    else:
        original = client.get(PATH, headers=ben).json()["graph"]
        original.pop("conversationSettings", None)
        save(client, ada, graph=original)
    state = "published" if finish == "publish" else "discarded"
    for auth in (ada, ben):
        assert drafts(client, auth) == []
        assert read(client, auth, draft) == {"state": state} | (
            {"revision": 2} if finish == "publish" else {}
        )


@pytest.mark.parametrize("fault", [None, "missing", "unreadable"])
def test_a_published_draft_names_its_own_revision_not_the_live_one(host, monkeypatch, fault):
    client, access, ada, ben = host
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    draft = drafts(client, ada)[0]["id"]
    for auth, timeout in ((ada, 45), (ben, 55)):
        save(client, auth, conversationSettings={"idleTimeoutSeconds": timeout})
        review = client.get(PATH + "/review", headers=auth).json()
        assert publish(client, auth, review).status_code == 200
        if auth is ada:
            first = access.authority.container.items["active"]["revisionId"]
    assert access.authority.container.items["active"]["revisionNumber"] == 3
    if fault == "missing":
        del access.authority.container.items[first]
    elif fault == "unreadable":
        access.authority.container.items[first]["graphHash"] = "0" * 64
    answer = {"state": "published"} | ({} if fault else {"revision": 2})
    assert read(client, ada, draft) == answer


def test_unknown_expired_and_foreign_drafts_are_gone(host):
    client, access, ada, _ = host
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    draft = drafts(client, ada)[0]["id"]
    items = access.authority.container.items
    for name in ("0" * 32, "active", "draft-v1-" + "0" * 64, draft.upper() + "x"):
        assert read(client, ada, name) == {"state": "gone"}

    # A draft and a finished action of another environment or tenant in the same store.
    foreign = {"namespace": "f" * 64, "owner": "f" * 64, "draftId": "f" * 32}
    for key, item in list(items.items()):
        if item.get("kind") == "draft-v1":
            identifier = "draft-v1-" + "f" * 64
        elif key.startswith(COMMAND_PREFIX):
            identifier = key[:-4] + "ffff"
        else:
            continue
        changed = {name: foreign[name] for name in foreign.keys() & item.keys()}
        items[identifier] = copy.deepcopy(item) | changed | {"id": identifier}
        if "ended" in item:
            items[identifier]["ended"] = True
    assert [row["id"] for row in drafts(client, ada)] == [draft]
    assert read(client, ada, "f" * 32) == {"state": "gone"}


def test_reading_never_writes_not_even_to_remove_an_expired_draft(host):
    client, access, ada, ben = host
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    draft = drafts(client, ada)[0]["id"]
    store = access.authority.container

    def snapshot():
        return copy.deepcopy((store.items, store.pending_receipts, len(store.batches)))

    before = snapshot()
    assert read(client, ada, draft)["state"] == read(client, ben, draft)["state"] == "open"
    assert snapshot() == before
    access.authority.advance(3600)
    later = int(access.authority.clock()) + 3600
    auth = principal_headers(access, expires_at=later)
    assert drafts(client, auth) == []
    assert read(client, auth, draft) == {"state": "gone"}
    assert len(store.batches) == before[2]
    if store.scans:
        assert snapshot() == before


def test_a_draft_that_expires_during_the_read_is_not_returned(host, monkeypatch):
    client, access, ada, _ = host
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    draft = drafts(client, ada)[0]["id"]
    environment = access.authority
    environment.advance(3599)
    auth = principal_headers(access, expires_at=int(environment.clock()) + 3600)
    original = GuardedConfigurationRepository.read_revision

    async def slow(self, identifier):
        document = await original(self, identifier)
        environment.advance(1)
        return document

    monkeypatch.setattr(GuardedConfigurationRepository, "read_revision", slow)
    assert read(client, auth, draft) == {"state": "gone"}


def test_history_returns_the_requested_number_of_newest_actions(host):
    client, access, ada, ben = host
    for value in range(21):
        save(client, ada, conversationSettings={"idleTimeoutSeconds": 45 + value})
        access.authority.advance(1)
    draft = drafts(client, ada)[0]["id"]
    save(client, ben, conversationSettings={"idleTimeoutSeconds": 90})

    body = read(client, ada, draft)
    assert len(body["history"]) == 20 and body["more"] is True
    assert body["history"][0]["at"] == "2030-01-01T00:00:20Z"
    assert read(client, ada, draft, "?history=20") == body
    expanded = read(client, ada, draft, "?history=21")
    assert expanded["history"] == [
        *body["history"],
        {"action": "Saved", "at": "2030-01-01T00:00:00Z"},
    ]
    assert expanded["more"] is False
    assert read(client, ada, draft, "?history=1000") == expanded
    for query in ("?history=19", "?history=1001", "?history=x", "?history=20&history=21"):
        assert client.get(f"{LIST}/{draft}{query}", headers=ada).status_code == 422
    for path in (f"{LIST}/{draft}?owner=other", f"{LIST}?history=20"):
        assert client.get(path, headers=ada).status_code == 403


def test_nobody_but_an_editor_of_this_host_reads_a_draft(host, draft_environments):
    client, access, ada, ben = host
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    draft = drafts(client, ada)[0]["id"]
    refused = [
        {"Origin": ORIGIN},
        ada | {"Origin": "https://other.invalid"},
        principal_headers(access, roles=("Configuration.Tester",)),
        principal_headers(access, actor_id="99999999-9999-4999-8999-999999999999"),
    ]
    with pytest.raises(HTTPException):  # Another tenant never gets a session.
        principal_headers(access, tenant_id="99999999-9999-4999-8999-999999999999")
    access.authority.revoke(access.authority.owners[1])
    refused.append(ben)
    for auth in refused:
        for path in (LIST, f"{LIST}/{draft}"):
            response = client.get(path, headers=auth)
            assert response.status_code in (401, 403)
            assert not any(text in response.text for text in (PROMPT, draft, *NAMES))
    for method in ("PUT", "POST", "DELETE", "PATCH"):
        assert client.request(method, f"{LIST}/{draft}", headers=ada).status_code == 405


def test_another_host_neither_lists_nor_reads_this_hosts_drafts(
    host, draft_environments, configuration_graph, validator
):
    from fastapi.testclient import TestClient

    from management_app.security import DraftAccess

    client, access, ada, _ = host
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    draft = drafts(client, ada)[0]["id"]
    other = DraftAccess(identity=access.identity, authority=draft_environments[1])
    app, _, harness = draft_host(other, configuration_graph, validator, expect_pending=False)
    with TestClient(app, base_url=ORIGIN) as second:
        assert drafts(second, ada) == []
        assert read(second, ada, draft) == {"state": "gone"}
    harness.verify()


def test_no_content_or_name_reaches_the_logs_even_after_a_failure(host, monkeypatch, caplog):
    client, access, ada, ben = host
    caplog.set_level("DEBUG")
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    draft = drafts(client, ada)[0]["id"]
    read(client, ben, draft)

    async def broken(self, identifier):
        raise RuntimeError(PROMPT + NAMES[0])

    monkeypatch.setattr(GuardedConfigurationRepository, "read_revision", broken)
    failed = client.get(f"{LIST}/{draft}", headers=ben)
    assert failed.status_code == 503
    monkeypatch.undo()
    stored = next(
        item for item in access.authority.container.items.values() if item.get("kind") == "draft-v1"
    )
    stored["graph"]["agents"][0]["unknown"] = PROMPT
    invalid = client.get(f"{LIST}/{draft}", headers=ben)
    assert invalid.status_code == 503
    for text in (PROMPT, *NAMES):
        assert text not in failed.text + invalid.text + caplog.text


def test_a_session_revoked_during_the_read_gets_no_draft(host, monkeypatch):
    client, access, ada, ben = host
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    draft = drafts(client, ada)[0]["id"]
    original = GuardedConfigurationRepository.read_revision

    async def revoking(self, identifier):
        access.authority.revoke(access.authority.owners[1])
        return await original(self, identifier)

    monkeypatch.setattr(GuardedConfigurationRepository, "read_revision", revoking)
    response = client.get(f"{LIST}/{draft}", headers=ben)
    assert response.status_code in (401, 403) and PROMPT not in response.text


@pytest.mark.parametrize("scan", ["drafts", "history", "outcome"])
def test_a_session_revoked_during_the_last_scan_gets_only_the_refusal(host, monkeypatch, scan):
    client, access, ada, ben = host
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    draft = drafts(client, ada)[0]["id"]
    if scan == "outcome":
        assert discard(client, ada).status_code == 200
    results = during_scan(
        monkeypatch, scan, lambda: access.authority.revoke(access.authority.owners[1])
    )
    path = LIST if scan == "drafts" else f"{LIST}/{draft}"
    response = client.get(path, headers=ben)
    assert len(results) == 1 and results[0]  # The scan itself still found something to hide.
    usual = client.get(path, headers=ben)
    assert response.status_code == usual.status_code == 401
    assert response.json() | {"correlation_id": ""} == usual.json() | {"correlation_id": ""}
    assert not any(text in response.text for text in (PROMPT, draft, *NAMES))


@pytest.mark.parametrize("scan", ["drafts", "history"])
def test_a_draft_that_expires_during_the_last_scan_is_not_returned(host, monkeypatch, scan):
    client, access, ada, _ = host
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    draft = drafts(client, ada)[0]["id"]
    environment = access.authority
    environment.advance(3599)
    auth = principal_headers(access, expires_at=int(environment.clock()) + 3600)
    before = copy.deepcopy(environment.container.items)
    results = during_scan(monkeypatch, scan, lambda: environment.advance(1))
    if scan == "drafts":
        assert drafts(client, auth) == []
    else:
        assert read(client, auth, draft) == {"state": "gone"}
    assert len(results) == 1 and results[0]
    if environment.container.scans:
        assert environment.container.items == before


@pytest.mark.parametrize("finish", ["publish", "discard"])
def test_a_draft_that_ends_during_the_read_returns_only_how_it_ended(host, monkeypatch, finish):
    client, _, ada, ben = host
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    draft = drafts(client, ada)[0]["id"]
    original = draft_review._changes
    statuses = []

    def ending(opened):  # The changes are compared in a thread, while the host serves the author.
        if finish == "publish":
            view = client.get(PATH + "/review", headers=ada).json()
            statuses.append(publish(client, ada, view).status_code)
        else:
            statuses.append(discard(client, ada).status_code)
        return original(opened)

    monkeypatch.setattr(draft_review, "_changes", ending)
    ended = {"state": "published", "revision": 2} if finish == "publish" else {"state": "discarded"}
    assert read(client, ben, draft) == ended
    assert statuses == [200]


@MEMORY_ONLY
def test_an_action_whose_retention_ends_during_the_lookup_is_not_used(host, monkeypatch):
    client, access, ada, _ = host
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    draft = drafts(client, ada)[0]["id"]
    assert discard(client, ada).status_code == 200
    environment = access.authority
    environment.advance(86400 - 2)
    auth = principal_headers(access, expires_at=int(environment.clock()) + 3600)
    assert read(client, auth, draft) == {"state": "discarded"}
    original = draft_reader._bounded_scan

    def slow(items):
        yield from original(items)
        environment.advance(1)

    # The search for the open draft takes the first second, the lookup of its actions the last.
    monkeypatch.setattr(draft_reader, "_bounded_scan", slow)
    assert read(client, auth, draft) == {"state": "gone"}


def test_without_the_setting_the_answers_name_no_approval_and_nothing_can_be_asked(host):
    client, _, ada, ben = host
    save(client, ada, graph=edited(client, ada, prompt=PROMPT))
    row = drafts(client, ben)[0]
    view = client.get(PATH + "/review", headers=ada).json()
    assert "state" not in row and "approval" not in view
    assert "approval" not in read(client, ben, row["id"])
    asked = client.put(PATH, headers=ada, json=command(view, action="request-review"))
    assert asked.status_code == 422
    decision = {"decision": "approve", "operation": view["operation"], "request": "r"}
    path = f"{PATH}/drafts/{row['id']}/decision"
    assert client.put(path, headers=ben, json=decision).status_code == 403
