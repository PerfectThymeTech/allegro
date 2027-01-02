"""Where a draft and a version came from, with a review by a second person."""

import json
from dataclasses import replace

import pytest

from management_app.services.configuration_publication import runtime_projection
from management_app.services.configuration_validation import ConversationLimits
from management_app.services.version_file import digest
from tests.contract.test_drafts import draft_access as draft_access
from tests.contract.test_drafts import headers, publish
from tests.contract.test_version_transfer import check, confirm, edited, file_of, settings_of
from tests.integration.test_release_approval import ADA, BEN, PATH
from tests.integration.test_release_approval import desk as desk
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key

NOTE = "Synthetic reason"


@pytest.fixture
def transfer(desk):
    """A desk whose version 2 is exported, while version 3 is live."""
    desk.save(45)
    release(desk, note=NOTE)
    desk.text = file_of(desk.client, desk.auth[ADA], desk.view()["base"])
    desk.save(50)
    desk.live = release(desk)
    return desk


def release(desk, **fields):
    """Publish Ada's draft after Ben approved it, and return the stored version."""
    assert desk.request().status_code == 200
    assert desk.decide(desk.seen()).status_code == 200
    answer = publish(desk.client, desk.auth[ADA], desk.view("/review"), **fields)
    assert answer.status_code == 200, answer.text
    return desk.store.items[desk.store.items["active"]["revisionId"]]


def use(desk, text):
    checked = check(desk.client, desk.auth[ADA], text).json()
    answer = confirm(desk.client, desk.auth[ADA], text, checked)
    assert answer.status_code == 200, answer.text


def done(response):
    assert response.status_code == 200, response.text


def test_a_draft_keeps_its_origin_until_something_else_replaces_it(transfer):
    desk = transfer
    file = json.loads(desk.text)
    origin = {
        "environment": "INT",
        "revisionNumber": 2,
        "content": digest(file["configuration"]),
        "note": NOTE,
    }

    def voice():
        done(
            desk.send(conversationSettings={"idleTimeoutSeconds": 45, "voiceInstructions": "Calm"})
        )

    def discard(target):
        done(desk.send(action="discard", target=target, confirm=target))

    kept = (
        voice,
        lambda: discard("Channel:conversationSettings:voiceInstructions"),
        lambda: done(desk.request()),
        lambda: done(desk.decide(desk.seen())),
    )
    use(desk, desk.text)
    assert desk.draft["origin"] == origin
    for event in kept:
        event()
        assert desk.draft["origin"] == origin

    first = next(
        item["id"] for item in desk.store.items.values() if item.get("revisionNumber") == 1
    )
    done(desk.send(action="load", revision=first, replace=True))
    assert "origin" not in desk.draft
    # Another file replaces an earlier origin. What isn't there isn't stored.
    use(desk, desk.text)
    use(desk, file_of(desk.client, desk.auth[ADA], first))
    assert desk.draft["origin"].keys() == {"environment", "revisionNumber", "content"}
    assert desk.draft["origin"]["revisionNumber"] == 1

    def expire():
        environment = desk.access.authority
        environment.advance(3600)
        owner = environment.owners[ADA]
        environment.owners = (
            replace(owner, expires_at=int(environment.clock()) + 3600),
            *environment.owners[1:],
        )
        desk.auth[ADA] = headers(desk.access, ADA)
        # The first read deletes the expired draft.
        assert desk.client.get(PATH, headers=desk.auth[ADA]).status_code == 409

    for event in (lambda: desk.save(50), lambda: discard("all"), expire):
        use(desk, desk.text)
        event()
        desk.save(40)
        assert "origin" not in desk.draft
        discard("all")


def edit(desk):
    desk.save(44)


def undone_edit(desk):
    desk.save(44)
    desk.save(45)


def other_content(desk):
    """Ben publishes, and **Update draft** brings his change."""
    graph = desk.view(who=BEN)["graph"]
    del graph["conversationSettings"]
    graph["agents"][0]["prompt"] = "Ben's prompt"
    done(desk.send(BEN, graph=graph))
    desk.release_of_ben()
    done(desk.send(path="/review", action="update", choices={}))


@pytest.mark.parametrize(
    ("file", "event", "changed"),
    [
        (str, None, False),
        (lambda text: edited(text, lambda file: file["configuration"]["agents"].reverse()), None)
        + (False,),
        (str, undone_edit, False),
        (str, edit, True),
        (str, other_content, True),
        (lambda text: text.replace('Seconds": 45', 'Seconds": 46'), None, True),
        # A voice that isn't offered here is left out.
        (lambda text: settings_of(text, voice="alloy"), None, True),
    ],
    ids=["same", "order", "undone", "edited", "updated", "by-hand", "left-out"],
)
def test_a_version_says_where_it_came_from(transfer, validator, file, event, changed):
    desk = transfer
    validator.conversation_limits = lambda: ConversationLimits({"marin": "English"}, 1024)
    use(desk, file(desk.text))
    if event is not None:
        event(desk)
    revision = release(desk)
    assert revision["publication"]["origin"] == {
        "environment": "INT",
        "revisionNumber": 2,
        "changed": changed,
    }
    # The note is only a suggestion, and a version without an import is stored as before.
    assert "releaseNote" not in revision["publication"]
    assert "origin" not in desk.live["publication"]
    assert "origin" not in json.dumps(runtime_projection(revision))
