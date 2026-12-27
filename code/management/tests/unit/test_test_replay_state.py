"""Which versions a replay offers, and what the confirmation checks again."""

import asyncio
from types import SimpleNamespace

import pytest

from management_app.state.test_replay import TestReplayState as ReplayState
from management_app.state.test_revision import DRAFT
from tests.integration.test_live_composition import reflex_environment  # noqa: F401
from tests.unit.test_overview_state import EDITOR, TESTER
from tests.unit.test_test_revision_state import COPY_ID, drafting, store  # noqa: F401
from tests.unit.test_test_session_state import lab, lab_page, session  # noqa: F401


@pytest.fixture
def replaying(drafting, lab, monkeypatch):  # noqa: F811
    """The page after a session on `run`, with the same reads for the question."""

    def show(run, *roles):
        roles = roles or (EDITOR, TESTER)
        page = drafting(*roles, run=run)
        session(page, "ended")
        page.parent_state.metadata |= {"revisionId": run, "revisionNumber": 2}
        state = page.substates[ReplayState.get_name()]

        async def view(sid, token, revision, **choice):
            return await asyncio.to_thread(
                lambda: lab(
                    *roles,
                    read_active=drafting.store.read_active,
                    read_revision=drafting.store.read_revision,
                    list_revisions=drafting.store.list_revisions,
                    copies=drafting.copies,
                    run=revision,
                    **choice,
                )
            )

        monkeypatch.setattr(ReplayState, "_lab", lambda self: SimpleNamespace(view=view))
        return state

    return show


def check(state, start=False):
    asyncio.run(ReplayState.event_handlers["check_version"].fn(state, start))


def copied(drafting, store, source='"one"'):  # noqa: F811
    """A session that ran on a frozen copy of the draft."""
    revision = store.documents[-1] | {"id": COPY_ID, "revisionNumber": 2}
    drafting.copies.copied = SimpleNamespace(source=source, revision=revision)


def names(state):
    return [row["name"] for row in state.offered]


def test_the_other_versions_are_offered_and_the_confirmed_one_is_named(replaying, drafting, store):  # noqa: F811
    first, live = store.publish(), store.publish()
    drafting.draft()
    state = replaying(live)
    state.ask_replay("compare", 3)
    # Until the version is checked, the button is off and an early click starts nothing.
    check(state, start=True)
    assert (state.checking, state.asking, state.replays) == (True, True, 0)
    check(state)
    assert not state.checking
    assert (names(state), state.version, state.version_problem) == (["My draft", "R1"], DRAFT, "")
    state.choose_version(live)
    assert state.version == DRAFT
    state.choose_version(first)
    assert state.checking
    check(state)
    # The next publication doesn't change what was confirmed.
    store.publish()
    check(state, start=True)
    assert (state.asking, state.replays, state.replay["version"]) == (False, 1, first)
    assert (state.replay["original"], state.replay["name"]) == ("R2", "R1")
    assert state.replay["names"]["agents"]
    # A second click finds no open question.
    check(state, start=True)
    assert state.replays == 1

    # The session's own version goes by its id too, although another one is live by now.
    state.ask_replay("text", 3)
    check(state)
    check(state, start=True)
    assert (state.replays, state.replay["version"]) == (2, live)


def test_a_tester_without_the_editor_role_gets_no_draft_and_no_names(replaying, drafting, store):  # noqa: F811
    first, live = store.publish(), store.publish()
    drafting.draft()
    state = replaying(live, TESTER)
    state.ask_replay("compare", 1)
    check(state)
    check(state, start=True)
    assert (names(state), state.replay["version"]) == (["R1"], first)
    assert state.replay["names"] == {"revisionId": first, "agents": {}, "tools": {}}


def test_only_a_session_on_the_same_draft_is_replayed_as_text(replaying, drafting, store):  # noqa: F811
    store.publish()
    drafting.draft()
    copied(drafting, store)
    state = replaying(COPY_ID)
    assert state.blocked == {"compare": "", "text": ""}
    state.ask_replay("text", 2)
    check(state)
    # The draft is saved again while the question is open.
    drafting.draft(item_tag='"two"')
    check(state, start=True)
    assert (state.asking, state.replays) == (True, 0)
    assert "changed" in state.version_problem and "changed" in state.blocked["text"]
    state.close_replay(False)
    state.ask_replay("text", 2)
    assert not state.asking
    # The draft as it is now is another version, and the names tell them apart.
    state.ask_replay("compare", 2)
    check(state)
    check(state, start=True)
    assert (state.replay["version"], state.replay["original"], state.replay["name"]) == (
        DRAFT,
        "My draft (earlier)",
        "My draft",
    )


def test_a_version_that_is_gone_or_unreadable_starts_nothing(replaying, drafting, store):  # noqa: F811
    first, live = store.publish(), store.publish()
    drafting.draft()
    state = replaying(live)
    state.ask_replay("compare", 1)
    check(state)
    drafting.copies.draft = None
    check(state, start=True)
    assert (names(state), state.replays) == (["R1"], 0)
    assert "no longer there" in state.version_problem
    state.choose_version(first)
    check(state)
    store.broken.add("content")
    check(state, start=True)
    assert state.asking and state.replays == 0 and "can't be read" in state.version_problem


def test_a_question_that_was_closed_during_its_check_starts_nothing(replaying, store, monkeypatch):  # noqa: F811
    store.publish()
    live = store.publish()
    state = replaying(live)
    state.ask_replay("compare", 1)
    check(state)
    read = state._lab().view

    async def closed_meanwhile(*arguments, **choice):
        state.close_replay(False)
        return await read(*arguments, **choice)

    lab_now = SimpleNamespace(view=closed_meanwhile)
    monkeypatch.setattr(ReplayState, "_lab", lambda self: lab_now)
    check(state, start=True)
    assert (state.asking, state.checking, state.replays) == (False, False, 0)
