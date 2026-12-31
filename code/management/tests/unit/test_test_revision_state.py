"""Which revisions Test Lab offers each role, what a choice does, and what it says beforehand."""

import asyncio
import copy
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from management_app.adapters.configuration_repository import listed_revisions
from management_app.models.test_session import RevisionChoice
from management_app.reflex_security import ReflexEventGuard
from management_app.services.configuration_publication import ConfigurationRejected, publication
from management_app.services.configuration_validation import ConversationLimits
from management_app.services.test_revisions import (
    RevisionChoices,
    checked_graph,
    limited_tools,
)
from management_app.state.test_revision import DRAFT
from management_app.state.test_session import PUBLISHED
from tests.conftest import capability_graph_document, configuration_graph_document
from tests.integration.test_live_composition import reflex_environment  # noqa: F401
from tests.unit.test_overview_state import EDITOR, TESTER
from tests.unit.test_test_session_state import STATUS, lab, lab_page, session  # noqa: F401

COPY_ID = "test-copy-" + "0" * 32


class Store:
    """Published revisions, newest last."""

    def __init__(self, validator):
        self.validator, self.documents, self.broken = validator, [], set()

    def publish(self, note="private note", graph=None):
        document, *_ = publication(
            self.validator,
            graph or configuration_graph_document(),
            actor="private-author",
            previous=self.documents[-1] if self.documents else None,
            authority=None,
            note=note,
        )
        self.documents.append(document)
        return document["id"]

    async def read_active(self):
        if "active" in self.broken:
            raise RuntimeError("synthetic")
        return copy.deepcopy(self.documents[-1]), "etag"

    async def read_revision(self, identifier):
        if "content" in self.broken:
            raise RuntimeError("synthetic")
        return copy.deepcopy(
            next((item for item in self.documents if item["id"] == identifier), None)
        )

    async def list_revisions(self, *, before, limit, exclude=""):
        if "list" in self.broken:
            raise RuntimeError("synthetic")
        return listed_revisions(self.documents, before=before, limit=limit, exclude=exclude)


@pytest.fixture
def store(lab):  # noqa: F811
    return Store(lab.repository.validator)


@pytest.fixture
def shown(lab_page, store):  # noqa: F811
    """The page as it is after a load with the current choice."""

    def show(*roles):
        state = page.get("state")
        page["state"] = lab_page(
            *(roles or (EDITOR, TESTER)),
            read_active=store.read_active,
            read_revision=store.read_revision,
            list_revisions=store.list_revisions,
            picked=state.tested if state else "",
            count=state._count if state else 20,
        )
        return page["state"]

    page = {}
    return show


def rows(state):
    return [row["name"] for row in state.revisions]


def test_a_tester_receives_only_number_and_date_and_an_editor_the_title(shown, store):
    store.publish("First private note")
    store.publish("Second private note")
    state = shown(TESTER)
    assert [set(row) for row in state.revisions] == [{"id", "name", "at", "title", "live"}] * 2
    assert [(row["name"], row["title"], row["live"]) for row in state.revisions] == [
        ("R2", "", True),
        ("R1", "", False),
    ]
    assert all(row["at"] for row in state.revisions)
    assert "private" not in str(state.dict())
    assert [row["title"] for row in shown(EDITOR, TESTER).revisions] == [
        "Second private note",
        "First private note",
    ]
    # Losing the editor role takes the titles along, even when the list can't be read again.
    store.broken = {"list"}
    assert [row["title"] for row in shown(TESTER).revisions] == ["", ""]


def test_twenty_earlier_revisions_at_a_time(shown, store):
    for _ in range(43):
        store.publish()
    state = shown()
    assert (len(state.revisions), rows(state)[:2], state.more_revisions) == (
        21,
        ["R43", "R42"],
        True,
    )
    for length, more in ((41, True), (43, False)):
        assert state.pick_revision(":more") is not None
        assert len(shown().revisions) == length and state.more_revisions is more
    assert state.tested == "" and state.revision_name == "R43 · Live"


def test_a_choice_applies_to_the_next_test_and_live_means_the_newest(shown, store):
    first = store.publish()
    second = store.publish()
    state = shown()
    assert (state.tested, state.revision_name) == ("", "R2 · Live")
    state.pick_revision("revision-unknown")
    assert state.tested == ""
    assert state.pick_revision(first) is not None
    # The facts of the other revision are gone before the new ones are read.
    assert (state.tested, state.facts["revision"], state.revision_name) == (
        first,
        "Revision 1",
        "R1",
    )
    assert shown().names["revisionId"] == first
    third = store.publish()
    assert (shown().tested, state.revision_name) == (first, "R1")
    state.pick_revision(third)
    assert (state.tested, state.revision_name) == ("", "R3 · Live")
    # A running session keeps the revision it began with.
    session(state, "ready", mode="text")
    state.parent_state.metadata |= {"revisionId": second, "revisionNumber": 2}
    assert (state.revision_value, state.revision_name) == (second, "R2")
    state.enter()
    assert state.tested == ""


@pytest.mark.parametrize("mode", ["text", "speech"])
def test_another_revision_asks_before_it_restarts_either_channel(shown, store, mode):
    first, live = store.publish(), store.publish()
    state = shown()
    session(state, "ready", mode=mode)
    state.parent_state.metadata |= {"revisionId": live, "revisionNumber": 2}
    state.pick_revision(live)
    assert not state.restart_open
    state.pick_revision(first)
    assert (state.restart_open, state.restart_revision, state.tested) == (True, "R1", "")
    state.cancel_restart()
    assert (state.tested, state.restarts) == ("", 0)
    state.pick_revision(first)
    assert state.confirm_restart() is not None
    assert (state.tested, state.restarts, state.restart_open) == (first, 1, False)
    for status in ("starting", "stopping"):
        session(state, status, mode=mode)
        assert status in state.revision_disabled
        state.pick_revision(live)
        assert state.tested == first


def test_a_failed_read_never_falls_back_to_live(shown, store):
    first = store.publish()
    store.publish()
    store.broken = {"list"}
    state = shown()
    assert "can't be read" in state.revision_disabled
    store.broken = set()
    assert shown().revision_disabled == ""
    state.pick_revision(first)
    for broken in ("list", "content", "active"):
        store.broken = {broken}
        assert (shown().tested, state.revision_name) == (first, "R1")
        # The known rows stay, but without a list that can be read nobody picks from them.
        unlisted = "" if broken == "content" else "Revisions can't be read. Tests use R1."
        assert state.revision_disabled == unlisted and len(state.revisions) == 2
        assert ("live revision isn't used instead" in state.revision_problem) is (broken != "list")
        store.broken = set()
        assert shown().revision_problem == state.revision_disabled == ""
    assert state.tested == first


def test_show_more_that_fails_keeps_the_choice_until_the_list_is_read_again(shown, store):
    for _ in range(23):
        store.publish()
    state = shown()
    picked = state.revisions[1]["id"]
    state.pick_revision(picked)
    state.pick_revision(":more")
    store.broken = {"list"}
    assert shown().revision_disabled == "Revisions can't be read. Tests use R22."
    assert (state.tested, len(state.revisions)) == (picked, 21)
    store.broken = set()
    assert shown().revision_disabled == ""
    assert (state.tested, len(state.revisions)) == (picked, 23)


def test_only_an_editor_reads_why_a_revision_fails_todays_checks(shown, store, monkeypatch):
    first = store.publish()
    store.publish()
    state = shown()
    state.pick_revision(first)
    issue = {"path": "agents[3].prompt", "rule_id": "secret", "message": "Synthetic"}
    monkeypatch.setattr(type(store.validator), "validate", lambda *args, **options: [issue])
    assert "no longer passes" in shown().revision_problem and len(state.revision_issues) == 1
    assert "no longer passes" in shown(TESTER).revision_problem and state.revision_issues == []


def change(graph, area, **fields):
    graph[area][0] |= fields


@pytest.mark.parametrize(
    ("limit", "names"),
    [
        (lambda live: None, []),
        (lambda live: change(live, "tools", name="Renamed", description="Other"), []),
        (lambda live: live["agents"][3].update(capabilityAssignments=[]), ["Public lookup"]),
        (lambda live: live["agents"][3].update(enabled=False), ["Public lookup"]),
        (lambda live: change(live, "communities", enabled=False), ["Public lookup"]),
        (lambda live: change(live, "tools", enabled=False), ["Public lookup"]),
        (lambda live: change(live, "tools", mcpConnectionId=None), ["Public lookup"]),
        (lambda live: change(live, "mcpConnections", enabled=False), ["Public lookup"]),
        (
            lambda live: change(live, "mcpConnections", approvedEndpointRef="other"),
            ["Public lookup"],
        ),
    ],
)
def test_exactly_the_tools_that_live_refuses_are_named(limit, names):
    tested, live = capability_graph_document(), capability_graph_document()
    limit(live)
    assert limited_tools(tested, live) == names
    # A tool that the tested revision doesn't allow either isn't a surprise.
    tested["tools"][0]["enabled"] = False
    assert limited_tools(tested, live) == []


def test_the_sentence_names_the_tools_to_every_tester(shown, store, monkeypatch):
    first = store.publish()
    store.publish()
    names = ["Refund lookup"]
    monkeypatch.setattr("management_app.state.test_session.limited_tools", lambda *pair: names)
    state = shown(TESTER)
    assert state.limited_tools == ""
    state.pick_revision(first)
    assert shown(TESTER).limited_tools == (
        "Refund lookup can't run in this test for agents that may not use it live."
    )
    names.append("Invoice lookup")
    assert shown(TESTER).limited_tools == (
        "Refund lookup and Invoice lookup can't run in this test for agents that may not use "
        "them live."
    )


@pytest.fixture
def drafting(lab_page, store, monkeypatch):  # noqa: F811
    """The page of an editor whose own draft and frozen copy are held in memory."""
    monkeypatch.setattr("management_app.state.test_session.DraftEventGuard", ReflexEventGuard)
    monkeypatch.setattr(
        ReflexEventGuard,
        "draft_scope",
        lambda self, sid, token: SimpleNamespace(session_digest="own"),
        raising=False,
    )

    class Copies:
        draft = copied = None

        async def own(self, session):
            if self.draft == "broken":
                raise RuntimeError("synthetic")
            return self.draft

        async def mine(self, session, identifier):
            return self.copied if identifier == COPY_ID else None

    copies, page = Copies(), {}

    def show(*roles, run=""):
        state = page.get("state")
        page["state"] = lab_page(
            *(roles or (EDITOR, TESTER)),
            read_active=store.read_active,
            read_revision=store.read_revision,
            list_revisions=store.list_revisions,
            copies=copies,
            run=run,
            picked=state.tested if state else "",
            language=state.language if state else "",
        )
        return page["state"]

    def draft(changed=(), **values):
        live = store.documents[-1]
        copies.draft = SimpleNamespace(
            stamps={name: datetime(2026, 11, 11, tzinfo=UTC) for name in changed or ("agent",)},
            base=live,
            live=(live, "live"),
            graph={key: live[key] for key in configuration_graph_document()},
            **({"base_etag": "live", "item_tag": '"one"'} | values),
        )
        return copies.draft

    show.copies, show.draft, show.store = copies, draft, store
    return show


def test_only_an_editor_with_a_draft_sees_it_and_losing_the_role_removes_it(drafting, store):
    store.publish()
    assert rows(drafting()) == ["R1"]
    drafting.draft(changed=("agent", "community"))
    state = drafting()
    assert rows(state) == ["My draft", "R1"] and state.revisions[0]["title"] == "2 changes"
    assert state.tested == "" and state.facts["revision"] == "Revision 1"
    state.pick_revision(DRAFT)
    state = drafting()
    assert (state.tested, state.facts["revision"]) == (DRAFT, "My draft")
    assert state.facts["revision_id"] == "" and not state.facts["earlier"]
    state = drafting(TESTER)
    assert rows(state) == ["R1"] and state.tested == ""
    assert "can't test drafts any more" in state.draft_gone


@pytest.mark.parametrize(
    "chosen",
    [{"voice": "gone"}, {"languageVoices": {"Welsh": "gone"}}, {"expectedLanguage": "Welsh"}],
    ids=["voice", "own", "expected"],
)
@pytest.mark.parametrize("listed", [True, False], ids=["known list", "unknown list"])
def test_a_draft_with_a_choice_that_is_no_longer_offered_can_be_tested(
    drafting, store, monkeypatch, chosen, listed
):
    store.publish()
    if listed:
        limits = ConversationLimits({"marin": "English"}, 1024)
        store.validator.conversation_limits = lambda: limits
    drafting.draft().graph["conversationSettings"] = chosen
    drafting().pick_revision(DRAFT)
    state = drafting()
    assert (state.revision_problem, state.revision_issues) == ("", [])
    # The ticket checks the draft again.
    copy = {"id": COPY_ID, "revision": store.documents[-1]}
    monkeypatch.setattr(drafting.copies, "frozen", lambda view, seconds: copy, raising=False)
    checked = asyncio.run(
        RevisionChoices(store, None, drafting.copies).check(
            RevisionChoice(kind="draft"), application=False, editor=True, session="own"
        )
    )
    assert checked.problems == () and checked.reason == "test_allowed"


def test_the_page_says_beforehand_what_a_draft_test_does_not_show(drafting, store):
    store.publish()
    graph = drafting.draft(base_etag="older").graph
    graph["conversationSettings"] = {"voicePlatformRules": "Reviewed rules"}
    drafting().pick_revision(DRAFT)
    state = drafting()
    behind, rules = state.revision_notes
    assert "was published since" in behind and "platform rules" in rules
    assert state.revision_problem == ""
    graph["agents"] = []
    state = drafting()
    assert "can't be tested or published yet" in state.revision_problem and state.revision_issues
    drafting.copies.draft = "broken"
    state = drafting()
    # A failed read is not a discarded draft, and no test may start on it.
    assert state.tested == DRAFT and state.revision_problem and not state.draft_gone
    assert rows(state) == ["My draft", "R1"]
    drafting.copies.draft = None
    state = drafting()
    assert state.tested == "" and "published or discarded" in state.draft_gone


def test_a_running_draft_test_says_when_the_draft_has_changed(drafting, store):
    store.publish()
    drafting.draft()
    drafting().pick_revision(DRAFT)
    state = drafting()
    copied = store.documents[-1] | {"id": COPY_ID, "revisionNumber": 2}
    drafting.copies.copied = SimpleNamespace(source='"one"', revision=copied)
    session(state, "ready")
    state.parent_state.metadata |= {"revisionId": COPY_ID, "revisionNumber": 2}
    state.follow()
    state = drafting(run=COPY_ID)
    assert (state.facts["revision"], state.facts["changed"]) == ("My draft", False)
    assert state.draft_running and not state.facts["earlier"]
    drafting.draft(item_tag='"two"')
    assert drafting(run=COPY_ID).facts["changed"]
    # The copy is deleted with its session, and the page still knows what it was made from.
    drafting.copies.copied = None
    assert drafting(run=COPY_ID).facts["changed"]


def test_a_draft_and_an_earlier_revision_bring_their_own_voices_for_a_language(drafting, store):
    store.validator.remember_status(STATUS | {"limits": {"maxOutputTokens": 4096}})
    earlier = store.publish(
        graph=configuration_graph_document()
        | {"conversationSettings": {"languageVoices": {"German": "nuri"}}}
    )
    store.publish()
    drafting.draft().graph |= {
        "conversationSettings": {"languageVoices": {"German": "nuri"}, "expectedLanguage": "German"}
    }
    state = drafting()
    state.pick_language("German")
    names = []
    for choice in ("", DRAFT, earlier):
        state._choose(choice)
        names.append((drafting().voice_name, state.facts["voice"]))
    assert names == [("Marin", "Marin"), ("Nuri", "Nuri"), ("Nuri", "Nuri")]
    state.pick_language(PUBLISHED)
    state._choose(DRAFT)
    assert drafting().voice_name == "Nuri"
    state._choose(earlier)
    assert drafting().voice_name == "Marin"
    # The voice left the catalog: a test on the earlier revision stays possible, as in the ticket.
    remaining = STATUS | {"supportedVoices": STATUS["supportedVoices"][:1]}
    store.validator.remember_status(remaining | {"limits": {"maxOutputTokens": 4096}})
    assert drafting().voice_name == "Marin" and state.revision_problem == ""


def test_an_earlier_revision_with_a_missing_general_voice_can_only_be_tested(drafting, store):
    store.validator.remember_status(STATUS | {"limits": {"maxOutputTokens": 4096}})
    earlier = store.publish(
        graph=configuration_graph_document() | {"conversationSettings": {"voice": "nuri"}}
    )
    store.publish()
    remaining = STATUS | {"supportedVoices": STATUS["supportedVoices"][:1]}
    store.validator.remember_status(remaining | {"limits": {"maxOutputTokens": 4096}})
    state = drafting()
    state._choose(earlier)
    assert drafting().revision_problem == ""
    # Loading it into a draft would publish the voice again, so that stays refused.
    revision = next(item for item in store.documents if item["id"] == earlier)
    with pytest.raises(ConfigurationRejected) as refused:
        checked_graph(revision, store.documents[-1], store.validator)
    assert [issue["rule_id"] for issue in refused.value.issues] == ["conversation_voice"]
