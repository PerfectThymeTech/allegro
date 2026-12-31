"""What a draft records for its readers, and going back to an earlier revision through it."""

import copy
from dataclasses import replace

import pytest

from management_app.adapters.configuration_repository import COMMAND_PREFIX, graph_document
from management_app.services.configuration_publication import runtime_projection
from management_app.services.configuration_validation import ConversationLimits
from tests.contract.test_drafts import command, headers, publish
from tests.contract.test_drafts import draft_access as draft_access
from tests.contract.test_drafts import draft_api as draft_api
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key

PATH = "/draft/v1"
NAME = "Ada Synthetic"
PROMPT = "Synthetic unpublished prompt"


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
        agent["prompt"] = PROMPT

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
    caplog.set_level("DEBUG")
    rename(access, NAME)
    auth = headers(access)
    view = client.get(PATH, headers=auth).json()
    graph = copy.deepcopy(view["graph"])
    graph["agents"][0]["prompt"] = PROMPT
    saved = client.put(PATH, headers=auth, json=command(view, graph=graph)).json()
    draft = stored(access)["draftId"]
    if finish == "publish":
        final = client.get(PATH + "/review", headers=auth).json()
        assert publish(client, auth, final, draftId=draft).status_code == 200
    else:
        final = saved
        discard = command(final, action="discard", target="all", confirm="all")
        assert client.put(PATH, headers=auth, json=discard).status_code == 200
    ended = recorded(access, final["operation"])
    assert (ended["draftId"], ended["ended"], ended["acknowledged"]) == (draft, True, True)
    assert stored(access) is None and len(sink.documents) == 2
    items = copy.deepcopy(access.authority.container.items)
    if finish == "publish":
        # Only the record of the new revision keeps the name, and the call service never gets it.
        revision = items[items["active"]["revisionId"]]
        assert NAME not in repr(runtime_projection(revision))
        assert NAME in repr(revision.pop("publication"))
    assert NAME not in repr(items) + repr(sink.documents) + caplog.text


def test_authors_name_neither_decides_nor_prints_access(draft_access):
    owner = draft_access.authority.owners[0]
    ticket = draft_access.identity.sessions.issue(replace(owner, display_name=NAME))
    digest = draft_access.identity.sessions.digest(ticket.cookie)
    scope = draft_access.require_session(digest)
    assert scope.author == NAME and NAME not in repr(scope)
    draft_access.recheck(replace(scope, author="Another name"))


def view(client, auth):
    response = client.get(PATH, headers=auth)
    assert response.status_code == 200
    return response.json()


def save(client, auth, **settings):
    current = command(view(client, auth), conversationSettings=settings)
    response = client.put(PATH, headers=auth, json=current)
    assert response.status_code == 200
    return response.json()


def release(client, access, auth, **settings):
    """Publish these settings through a draft and return the new live revision."""
    save(client, auth, **settings)
    assert publish(client, auth, client.get(PATH + "/review", headers=auth).json()).is_success
    return live(access)


def live(access):
    items = access.authority.container.items
    return items[items["active"]["revisionId"]]


def release_agents(client, access, auth, *numbers, prompt=PROMPT):
    """Publish a new prompt for these agents through a draft and return the new live revision."""
    graph = graph_document(live(access))
    for number in numbers:
        graph["agents"][number]["prompt"] = prompt
    saved = client.put(PATH, headers=auth, json=command(view(client, auth), graph=graph))
    assert saved.status_code == 200
    return publish_mine(client, access, auth)


def publish_mine(client, access, auth):
    """Publish the only open draft and return the new live revision."""
    review = client.get(PATH + "/review", headers=auth).json()
    # The ID comes from the store, because the list of drafts gives up on a slow machine.
    assert publish(client, auth, review, draftId=stored(access)["draftId"]).is_success
    return live(access)


def load(client, auth, revision, current=None, *, replacing=False, **fields):
    fields = {"action": "load", "revision": revision["id"], "replace": replacing} | fields
    return client.put(PATH, headers=auth, json=command(current or view(client, auth), **fields))


def test_a_published_draft_names_its_publisher(draft_api):
    client, access, _ = draft_api
    rename(access, NAME)
    published = release_agents(client, access, headers(access), 0)
    record, changed = published["publication"], published["agents"][0]["agentId"]
    names = (record["publishedByName"], record["agentStamps"][changed]["changedByName"])
    assert names == (NAME, NAME)


def names(revision):
    """The publisher's name and the name at each agent, in the order of the agents."""
    record = revision["publication"]
    stamps = [record["agentStamps"][agent["agentId"]] for agent in revision["agents"]]
    return record["publishedByName"], [stamp["changedByName"] for stamp in stamps]


def test_later_publishes_keep_the_names_of_earlier_revisions(draft_api):
    client, access, _ = draft_api
    owners = access.authority.owners
    access.authority.owners = (
        replace(owners[0], display_name=NAME),
        replace(owners[1], display_name="Ben Synthetic"),
    )
    ada, ben = headers(access), headers(access, 1)
    first = copy.deepcopy(live(access))
    unnamed = names(first)[1][2:]
    second = copy.deepcopy(release_agents(client, access, ada, 0))
    third = copy.deepcopy(release_agents(client, access, ben, 1))
    assert names(second) == (NAME, [NAME, "", *unnamed])
    assert names(third) == ("Ben Synthetic", [NAME, "Ben Synthetic", *unnamed])

    # Going back to the second revision changes one agent, so only this one gets a new name.
    assert load(client, ada, second).status_code == 200
    fourth = publish_mine(client, access, ada)
    assert graph_document(fourth) == graph_document(second)
    assert names(fourth) == (NAME, [NAME, NAME, *unnamed])
    items = access.authority.container.items
    assert [items[revision["id"]] for revision in (first, second, third)] == [first, second, third]


def test_without_a_name_in_the_sign_in_the_revision_has_none(draft_api):
    client, access, _ = draft_api
    rename(access, "")
    published = release_agents(client, access, headers(access), 0)
    publisher, agents = names(published)
    assert (publisher, agents[0]) == ("", "")


def test_loading_starts_or_replaces_my_draft_and_only_publishing_changes_live(draft_api, caplog):
    client, access, sink = draft_api
    rename(access, NAME)
    auth = headers(access)
    first = live(access)
    second = release(client, access, auth, idleTimeoutSeconds=45)

    loaded = load(client, auth, first)
    assert loaded.status_code == 200 and loaded.headers["cache-control"] == "private, no-store"
    body = loaded.json()
    assert body["graph"] == graph_document(first) and body["updateRequired"] is False
    assert (body["revisionNumber"], len(body["changes"])) == (2, 1)
    assert live(access) == second

    discard = command(body, action="discard", target="all", confirm="all")
    assert client.put(PATH, headers=auth, json=discard).status_code == 200
    save(client, auth, idleTimeoutSeconds=45, voiceInstructions=PROMPT)
    draft = stored(access)
    access.authority.advance(600)
    current = view(client, auth)
    replaced = load(client, auth, first, current, replacing=True)
    assert replaced.status_code == 200
    # The whole revision, never a merge; the same draft, which now ends counted from the load.
    assert replaced.json()["graph"] == graph_document(first) and live(access) == second
    after = stored(access)
    assert (after["draftId"], after["created"]) == (draft["draftId"], draft["created"])
    assert (draft["expires"], after["expires"]) == (
        "2030-01-01T01:00:00+00:00",
        "2030-01-01T01:10:00+00:00",
    )
    assert set(after["stamps"].values()) == {"2030-01-01T00:10:00+00:00"}
    receipt = recorded(access, current["operation"])
    assert (receipt["draftId"], receipt["ended"]) == (draft["draftId"], False)
    assert receipt["receipt"]["action"] == "draft.load"
    history = client.get(f"{PATH}/drafts/{draft['draftId']}", headers=auth).json()["history"]
    assert [entry["action"] for entry in history] == ["Loaded", "Saved"]
    assert sink.documents["audit-draft-" + current["operation"]]["action"] == "draft.load"
    kept = [item for key, item in access.authority.container.items.items() if "command" in key]
    for private in (NAME, PROMPT):
        assert private not in repr(kept) + repr(sink.documents) + caplog.text

    review = client.get(PATH + "/review", headers=auth).json()
    assert publish(client, auth, review).status_code == 200
    assert live(access)["revisionNumber"] == 3
    assert graph_document(live(access)) == graph_document(first)


@pytest.mark.parametrize("has_draft", [False, True])
@pytest.mark.parametrize(
    ("case", "status"),
    [
        ("other replace", 409),
        ("stale version", 409),
        ("colleague's version", 409),
        ("live moved on", 409),
        ("repeated", 409),
        ("equal to live", 422),
        ("unknown", 422),
        ("not a revision", 422),
        ("replace without a choice", 422),
        ("extra field", 422),
    ],
)
def test_a_refused_load_changes_neither_draft_nor_live(draft_api, case, status, has_draft):
    client, access, _ = draft_api
    auth, peer = headers(access), headers(access, 1)
    first = live(access)
    release(client, access, auth, idleTimeoutSeconds=45)
    if has_draft:
        save(client, auth, idleTimeoutSeconds=50)
    revision, fields = first, {}
    current, replacing = view(client, auth), has_draft
    if case == "other replace":
        replacing = not has_draft
    elif case == "stale version":
        save(client, auth, idleTimeoutSeconds=55)
        replacing = True
    elif case == "colleague's version":
        current = current | {"version": view(client, peer)["version"]}
    elif case == "live moved on":
        release(client, access, peer, idleTimeoutSeconds=60)
    elif case == "repeated":
        assert load(client, auth, first, current, replacing=replacing).status_code == 200
        replacing = True
    elif case == "equal to live":
        revision = live(access)
    elif case == "unknown":
        revision = {"id": "revision-" + "0" * 32}
    elif case == "not a revision":
        revision = {"id": "active"}
    elif case == "replace without a choice":
        fields = {"replace": "true"}
    else:
        fields = {"target": "all"}
    before = copy.deepcopy(access.authority.container.items)
    response = load(client, auth, revision, current, replacing=replacing, **fields)
    assert response.status_code == status
    assert access.authority.container.items == before
    codes = [issue["code"] for issue in response.json().get("errors", [])]
    assert codes == (["revision_matches_live"] if case == "equal to live" else [])


def test_no_action_with_my_version_reaches_a_colleagues_draft(draft_api):
    client, access, _ = draft_api
    auth, peer = headers(access), headers(access, 1)
    first = live(access)
    release(client, access, auth, idleTimeoutSeconds=45)
    theirs = save(client, peer, idleTimeoutSeconds=50)
    before = copy.deepcopy(access.authority.container.items)
    discard = command(theirs, action="discard", target="all", confirm="all")
    assert client.put(PATH, headers=auth, json=discard).status_code == 409
    assert load(client, auth, first, theirs, replacing=True).status_code == 409
    assert access.authority.container.items == before


def test_a_revision_that_fails_todays_validation_is_not_loaded(draft_api, validator):
    client, access, _ = draft_api
    auth = headers(access)
    old = release(client, access, auth, maxOutputTokens=2000)
    release(client, access, auth, maxOutputTokens=500)
    save(client, auth, maxOutputTokens=600)
    validator.conversation_limits = lambda: ConversationLimits(frozenset(), 1000)
    current = view(client, auth)
    before = copy.deepcopy(access.authority.container.items)
    response = load(client, auth, old, current, replacing=True)
    assert response.status_code == 422
    [issue] = response.json()["errors"]
    assert issue["path"] == "conversationSettings.maxOutputTokens"
    assert access.authority.container.items == before


@pytest.mark.parametrize("refused", [False, True])
def test_a_refused_load_names_the_item_but_no_refused_name(
    draft_api, validator, monkeypatch, caplog, refused
):
    client, access, _ = draft_api
    auth = headers(access)
    old = release(client, access, auth, maxOutputTokens=2000)
    release(client, access, auth, maxOutputTokens=500)
    name = old["agents"][3]["name"]
    paths = ["agents[3].prompt"] + ["agents[3].name"] * refused
    issues = [
        validator.detector.issue(path, "credential_literal_prohibited", "bearer_token")
        for path in paths
    ]
    monkeypatch.setattr(validator, "validate", lambda *args, **kw: issues)
    with caplog.at_level("DEBUG"):
        response = load(client, auth, old)
    assert response.status_code == 422
    errors = response.json()["errors"]
    assert [error["path"] for error in errors] == paths
    assert [error.get("name") for error in errors] == ([None, None] if refused else [name])
    assert (name in response.text) is not refused and old["agents"][3][
        "prompt"
    ] not in response.text
    assert name not in caplog.text


def test_a_problem_that_only_blocks_publishing_loads_and_shows_at_publish(
    draft_api, validator, monkeypatch
):
    client, access, _ = draft_api
    auth = headers(access)
    graph = graph_document(live(access))
    graph["communities"][0]["routingDescription"] = ""
    saved = client.put(PATH, headers=auth, json=command(view(client, auth), graph=graph))
    assert saved.status_code == 200
    # Published before a description was required.
    validate = validator.validate
    with monkeypatch.context() as earlier:
        earlier.setattr(
            validator, "validate", lambda *args, **kw: validate(*args, **kw | {"publishing": False})
        )
        review = client.get(PATH + "/review", headers=auth).json()
        assert publish(client, auth, review).status_code == 200
    old = live(access)
    graph["communities"][0]["routingDescription"] = "Synthetic routing"
    saved = client.put(PATH, headers=auth, json=command(view(client, auth), graph=graph))
    assert saved.status_code == 200
    review = client.get(PATH + "/review", headers=auth).json()
    assert publish(client, auth, review).status_code == 200

    assert load(client, auth, old).status_code == 200
    review = client.get(PATH + "/review", headers=auth).json()
    assert [issue["code"] for issue in review["blockers"]] == ["community_description_required"]
    assert publish(client, auth, review).status_code == 422
    assert live(access)["revisionNumber"] == 3
