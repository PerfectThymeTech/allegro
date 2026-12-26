"""What a draft records for its readers: which draft, who saved it and how it ended."""

import copy
from dataclasses import replace

import pytest

from management_app.adapters.configuration_repository import COMMAND_PREFIX
from tests.contract.test_drafts import command, headers, publish
from tests.contract.test_drafts import draft_access as draft_access
from tests.contract.test_drafts import draft_api as draft_api
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key

PATH = "/draft/v1"
NAME = "Ada Synthetic"


def rename(access, name):
    env = access.authority
    env.owners = (replace(env.owners[0], display_name=name), *env.owners[1:])


def stored(access):
    drafts = [
        item for item in access.authority.container.items.values() if item.get("kind") == "draft-v1"
    ]
    assert len(drafts) <= 1
    return drafts[0] if drafts else None


def recorded(access, operation):
    return access.authority.container.items[COMMAND_PREFIX + operation]


def test_draft_keeps_its_identifier_until_it_ends_and_names_its_last_author(draft_api):
    client, access, _ = draft_api
    rename(access, NAME)
    auth = headers(access)
    view = client.get(PATH, headers=auth).json()
    live = view["graph"]
    edited = copy.deepcopy(live)
    for agent in edited["agents"][:2]:
        agent["prompt"] = "Synthetic unpublished prompt"

    def send(**fields):
        nonlocal view
        operation = view["operation"]
        response = client.put(PATH, headers=auth, json=command(view, **fields))
        assert response.status_code == 200
        view = response.json()
        return recorded(access, operation)

    first = send(graph=edited)
    draft = stored(access)
    assert draft["author"] == NAME
    assert (first["draftId"], first["ended"]) == (draft["draftId"], False)

    rename(access, "")
    auth = headers(access)
    target = view["changes"][0]["key"]
    partial = send(action="discard", target=target, confirm=target)
    assert (partial["draftId"], partial["ended"]) == (draft["draftId"], False)
    assert stored(access)["draftId"] == draft["draftId"] and stored(access)["author"] == ""

    # Saving the live values again leaves no change, so it ends the draft like a discard.
    unchanged = send(graph=live)
    assert (unchanged["draftId"], unchanged["ended"]) == (draft["draftId"], True)
    assert stored(access) is None

    send(graph=edited)
    assert stored(access)["draftId"] != draft["draftId"]


@pytest.mark.parametrize("finish", ["discard", "publish"])
def test_ending_a_draft_is_recorded_without_the_authors_name(draft_api, caplog, finish):
    client, access, sink = draft_api
    rename(access, NAME)
    auth = headers(access)
    view = client.get(PATH, headers=auth).json()
    save = command(view, conversationSettings={"idleTimeoutSeconds": 45})
    saved = client.put(PATH, headers=auth, json=save).json()
    draft = stored(access)["draftId"]
    if finish == "publish":
        final = client.get(PATH + "/review", headers=auth).json()
        assert publish(client, auth, final).status_code == 200
    else:
        final = saved
        discard = command(final, action="discard", target="all", confirm="all")
        assert client.put(PATH, headers=auth, json=discard).status_code == 200
    ended = recorded(access, final["operation"])
    assert (ended["draftId"], ended["ended"], ended["acknowledged"]) == (draft, True, True)
    assert stored(access) is None and len(sink.documents) == 2
    assert NAME not in repr(access.authority.container.items) + repr(sink.documents) + caplog.text


def test_authors_name_neither_decides_nor_prints_access(draft_access):
    owner = draft_access.authority.owners[0]
    ticket = draft_access.identity.sessions.issue(replace(owner, display_name=NAME))
    digest = draft_access.identity.sessions.digest(ticket.cookie)
    scope = draft_access.require_session(digest)
    assert scope.author == NAME and NAME not in repr(scope)
    draft_access.recheck(replace(scope, author="Another name"))
