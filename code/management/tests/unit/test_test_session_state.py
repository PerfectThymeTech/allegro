"""What Test Lab tells each role about the published revision, and what a voice choice does."""

import asyncio
import copy
from dataclasses import replace

import pytest
import reflex as rx
from fastapi import HTTPException
from reflex.istate.data import RouterData, SessionData

from management_app.page_registry import V2
from management_app.state.test_session import PUBLISHED, LabView, published_voice
from management_app.state.test_session import TestSessionState as LabState
from tests.integration.test_live_composition import reflex_environment  # noqa: F401
from tests.unit.test_overview_state import EDITOR, TESTER, composed, connect

VOICES = [
    {"id": "marin", "name": "Marin", "language": "English", "accent": None, "presentation": None},
    {"id": "nuri", "name": "Nuri", "language": "German", "accent": None, "presentation": None},
]
STATUS = {"supportedVoices": VOICES, "defaults": {"voice": "marin", "idleTimeoutSeconds": 120}}


async def status():
    return copy.deepcopy(STATUS)


async def unreadable():
    raise PermissionError("synthetic")


async def nothing():
    return None


@pytest.fixture
def lab(monkeypatch):
    state = composed(monkeypatch, V2)
    # A tester without the editor role may test, so the server must leave out what they may not see.
    monkeypatch.setattr("management_app.security.TESTER_ONLY_TESTS", True)
    services = replace(state.lab_services, fetch_status=status)

    def view(*roles, run="", picked="", count=20, language="", running="", **changes):
        choice = {"picked": picked, "count": count, "language": language}
        if running:
            choice |= {"run_language": running, "spoken": True}
        return asyncio.run(
            replace(services, **changes).view(*connect(state, *roles), run, **choice)
        )

    view.repository = state.management_repository
    view.services, view.connect = services, lambda *roles: connect(state, *roles)
    return view


def published(lab, **settings):
    document = asyncio.run(lab.repository.read_active())[0] | {"conversationSettings": settings}

    async def read():
        return copy.deepcopy(document), "etag"

    return read


def names(view):
    return [voice["name"] for group in view.voices for voice in group["voices"]]


def test_only_an_editor_receives_the_published_voice(lab):
    read = published(lab, voice="nuri")
    editor, tester = lab(EDITOR, TESTER, read_active=read), lab(TESTER, read_active=read)
    assert (editor.own_voice, tester.own_voice) == ("nuri", "")
    assert names(editor) == names(tester) == ["Marin", "Nuri"]
    marked = [v["id"] for group in editor.voices for v in group["voices"] if v["default"]]
    assert marked == ["nuri"]
    assert not any(v["default"] for group in tester.voices for v in group["voices"])
    # Without a voice, or with one that the catalog no longer has, calls use the default one.
    assert lab(EDITOR, TESTER, read_active=published(lab)).own_voice == "marin"
    assert lab(EDITOR, TESTER, read_active=published(lab, voice="retired")).own_voice == "marin"


def test_every_chosen_voice_counts_while_the_catalog_cannot_be_read():
    document = {"conversationSettings": {"voice": "retired", "languageVoices": {"German": "old"}}}
    status = {"supportedVoices": [{"id": "marin"}], "defaults": {"voice": "marin"}}
    assert published_voice(document, None) == "retired"
    assert published_voice(document, None, "German") == "old"
    assert published_voice({}, None) == ""
    assert published_voice(document, status) == "marin"
    assert published_voice(document, status, "German") == "marin"


@pytest.mark.parametrize("roles", [(), (EDITOR,), (TESTER,)])
def test_who_may_not_test_gets_no_facts_in_the_state(lab, monkeypatch, roles):
    monkeypatch.setattr("management_app.security.TESTER_ONLY_TESTS", False)
    with pytest.raises(HTTPException) as refused:
        lab(*roles)
    assert refused.value.status_code == 403

    root = rx.State(_reflex_internal_init=True)
    state = root.get_substate(LabState.get_full_name().split("."))
    monkeypatch.setattr(LabState, "_lab", lambda self: lab.services)

    def load(*roles):
        sid, token = lab.connect(*roles)
        root.router = RouterData(session=SessionData(client_token=token, session_id=sid))
        asyncio.run(LabState.event_handlers["load"].fn(state))
        return state.facts["revision"], bool(state.voices), bool(state.names["agents"])

    assert load(EDITOR, TESTER) == ("Revision 1", True, True)
    # The same page after the role that allowed the test was taken away.
    assert load(*roles) == ("Nothing published", False, False)
    assert state.own_voice == "" and state.facts["agent"] == "Not available"
    state.follow()
    state.pick("nuri")
    assert state.picked == "" and state.voices == []


def test_nothing_published_and_a_failed_catalog_are_told_apart(lab):
    assert lab(EDITOR, TESTER, read_active=nothing).published is False
    failed = lab(EDITOR, TESTER, fetch_status=unreadable)
    assert failed.published and failed.voices is None and failed.own_voice == ""


def revision(number, **settings):
    agents = [
        {"agentId": "agent-billing", "name": "Billing", "role": "expert"},
        {"agentId": "agent-welcome", "name": f"Welcome {number}", "role": "welcome"},
    ]
    return {
        "id": f"revision-{number}",
        "revisionNumber": number,
        "createdAt": "2026-11-11T10:00:00Z",
        "agents": agents,
        "tools": [],
        "conversationSettings": settings,
    }


def test_the_facts_come_from_the_session_and_only_an_editor_gets_names(lab_page):
    revisions = {"revision-1": revision(1, voice="nuri", idleTimeoutSeconds=45)}

    async def newest():
        return revision(2), "etag"

    async def by_id(name):
        return revisions.get(name)

    def shown(*roles, run=""):
        return lab_page(*roles, run=run, read_active=newest, read_revision=by_id)

    state = shown(EDITOR, TESTER)
    before = state.facts
    assert (before["revision"], before["revision_id"]) == ("Revision 2", "revision-2")
    assert (before["agent"], before["voice"], before["idle"]) == ("Welcome 2", "Marin", "2 minutes")
    assert before["conversation_id"] == "" and "Text:" in before["retention"]

    def run(voice=None, status="ready"):
        session(state, status, voice=voice)
        state.parent_state.metadata |= {
            "sessionId": "session-1",
            "revisionId": "revision-1",
            "revisionNumber": 1,
            "conversationId": "conversation-1",
        }

    run("marin")
    assert state.follow() is not None
    # Nothing of the newer revision is shown while the session's own one is being read.
    assert (state.facts["agent"], state.facts["idle"]) == ("Agent", "Not available")
    state = shown(EDITOR, TESTER, run="revision-1")
    during = state.facts
    assert (during["revision"], during["conversation_id"]) == ("Revision 1", "conversation-1")
    assert (during["agent"], during["idle"]) == ("Welcome 1", "45 seconds")
    assert (during["voice"], during["test_only"]) == ("Marin", True)
    run("marin", status="ended")
    state.follow()
    state.pick("nuri")
    assert state.picked == "nuri" and state.facts == during

    state = shown(TESTER, run="revision-1")
    facts = state.facts
    assert (facts["agent"], facts["voice"], facts["idle"]) == ("Agent", "Marin", "")
    state.parent_state.metadata = {}
    state.pick(":published")
    facts = state.facts
    assert (facts["agent"], facts["voice"], facts["idle"]) == ("Agent", "Published voice", "")
    hidden = str(state._next) + str(state._run)
    assert not any(value in hidden for value in ("Welcome", "Billing", "Nuri", "45"))


def test_nothing_is_invented_without_a_published_revision(lab_page):
    facts = lab_page(EDITOR, TESTER, read_active=nothing).facts
    assert (facts["revision"], facts["revision_id"]) == ("Nothing published", "")
    assert facts["agent"] == facts["voice"] == facts["idle"] == "Not available"


@pytest.fixture
def lab_page(lab, monkeypatch):
    root = rx.State(_reflex_internal_init=True)
    state = root.get_substate(LabState.get_full_name().split("."))
    role = {"editor": True}
    monkeypatch.setattr(LabState, "_role", lambda self: role["editor"])

    def show(*roles, **changes):
        view = lab(*roles, **changes)
        role["editor"] = view.editor
        state._apply(view)
        return state

    show.role = role
    return show


def session(state, status, mode="speech", voice=None):
    console = state.parent_state
    console.status, console.mode = status, mode
    console.metadata = {"voice": voice}


def test_the_own_voice_removes_a_choice_for_an_editor_only(lab_page, lab):
    before = asyncio.run(lab.repository.read_active())
    read = published(lab, voice="nuri")
    state = lab_page(EDITOR, TESTER, read_active=read)
    assert (state.voice_name, state.voice_value, state.voice_disabled) == ("Nuri", "nuri", "")
    state.pick("marin")
    assert (state.picked, state.voice_name) == ("marin", "Marin")
    state.pick("nuri")
    assert (state.picked, state.voice_name) == ("", "Nuri")
    state = lab_page(TESTER, read_active=read)
    assert (state.voice_name, state.voice_value) == ("Published voice", PUBLISHED)
    # Removing the choice here would tell the tester which voice is published.
    state.pick("nuri")
    assert (state.picked, state.voice_name) == ("nuri", "Nuri")
    state.pick(PUBLISHED)
    assert (state.picked, state.voice_name) == ("", "Published voice")
    state.pick("unknown")
    assert state.picked == ""
    assert asyncio.run(lab.repository.read_active()) == before


def spoken(state):
    return state.voice_name, state.facts["voice"]


def test_the_published_voice_follows_the_language_of_the_next_test(lab_page, lab):
    german = {"voice": "marin", "languageVoices": {"German": "nuri"}}

    def shown(state, *roles, read_active=None):
        return lab_page(
            *roles,
            language=state.language if state else "",
            read_active=read_active or published(lab, **german),
        )

    state = shown(None, EDITOR, TESTER)
    assert state.languages == ["English", "German"]
    assert (state.language_value, state.language_disabled) == (PUBLISHED, "")
    assert spoken(state) == ("Marin", "Marin")
    for language, name in (("German", "Nuri"), ("English", "Marin")):
        assert state.pick_language(language) is not None
        assert state.language_value == state.language_choice == language
        assert spoken(shown(state, EDITOR, TESTER)) == (name, name)
    # Without a choice, the version's own language decides.
    state.pick_language(PUBLISHED)
    expected = published(lab, **german, expectedLanguage="German")
    assert spoken(shown(state, EDITOR, TESTER, read_active=expected)) == ("Nuri", "Nuri")
    # An own pick wins.
    state.pick_language("German")
    state = shown(state, EDITOR, TESTER)
    state.pick("marin")
    assert spoken(state) == ("Marin", "Marin") and state.facts["test_only"]
    state.pick(PUBLISHED)
    # Who only tests learns nothing about the settings.
    assert spoken(shown(state, TESTER)) == ("Published voice", "Published voice")
    assert state.language_value == "German" and state.own_voice == ""


def test_the_language_stays_with_a_running_voice_test(lab_page):
    state = lab_page(EDITOR, TESTER)
    state.pick_language("German")
    session(state, "ready")
    # The test that runs began without the language, so the page shows that one.
    assert state.language_value == PUBLISHED and "next test" in state.language_disabled
    state.parent_state.metadata = {"language": "German"}
    assert state.language_value == "German"
    assert "next test" in state.language_note
    # While a session starts or stops, the voice next to it already says why.
    for status in ("starting", "stopping"):
        session(state, status)
        assert state.language_disabled != "" and state.language_note == ""
    session(state, "ready")
    assert state.pick_language("English") is None and state.language == "German"
    session(state, "ready", mode="text")
    assert state.language_disabled == ""
    state.pick_language("English")
    assert state.language == "English"
    state.pick_language("French")
    assert state.language == "English"


def test_a_language_that_left_the_list_is_dropped_with_a_message(lab_page):
    async def shorter():
        return copy.deepcopy(STATUS) | {"supportedVoices": VOICES[:1]}

    state = lab_page(EDITOR, TESTER)
    state.pick_language("German")
    lab_page(EDITOR, TESTER, fetch_status=unreadable)
    assert (state.language_choice, state.language) == ("", "German")
    assert state.language_disabled != ""
    lab_page(EDITOR, TESTER, fetch_status=shorter)
    assert (state.language, state.language_disabled) == ("", "")
    assert "no longer available" in state.language_note
    state.pick_language("English")
    assert state.language_note == ""
    state.enter()
    assert state.language == ""


def test_a_dropped_language_gives_way_to_the_one_of_the_version(lab_page, lab):
    french = VOICES[0] | {"id": "brise", "name": "Brise", "language": "French"}
    settings = {
        "voice": "marin",
        "expectedLanguage": "French",
        "languageVoices": {"German": "nuri", "French": "brise"},
    }

    async def without_german():
        return copy.deepcopy(STATUS) | {"supportedVoices": [VOICES[0], french]}

    async def complete():
        return copy.deepcopy(STATUS) | {"supportedVoices": [*VOICES, french]}

    def shown(catalog, **changes):
        read = published(lab, **settings)
        return lab_page(
            EDITOR, TESTER, language="German", read_active=read, fetch_status=catalog, **changes
        )

    shown(complete).pick_language("German")
    assert spoken(shown(complete)) == ("Nuri", "Nuri")
    # The next test starts in French, so the page names its voice and not the general one.
    state = shown(without_german)
    assert state.language_gone and state.language == ""
    assert spoken(state) == ("Brise", "Brise")
    # A test that runs keeps its own language, whatever the next one starts in.
    state = shown(complete, running="English")
    assert spoken(state) == ("Marin", "Nuri")


def test_a_choice_during_a_voice_session_waits_for_the_confirmation(lab_page):
    state = lab_page(EDITOR, TESTER)
    session(state, "ready", mode="text")
    state.pick("nuri")
    assert (state.picked, state.restart_open) == ("nuri", False)
    session(state, "ready", voice="nuri")
    state.pick("nuri")
    assert not state.restart_open
    state.pick("marin")
    assert state.restart_open and state.picked == "nuri"
    state.cancel_restart()
    assert (state.picked, state.restarts) == ("nuri", 0)
    state.confirm_restart()
    assert state.restarts == 0
    state.pick("marin")
    state.confirm_restart()
    state.confirm_restart()
    assert (state.picked, state.restarts, state.restart_open) == ("", 1, False)


def test_the_voice_is_disabled_with_a_reason_and_a_lost_role_clears_it(lab_page):
    state = lab_page(EDITOR, TESTER)
    for status, reason in (("starting", "starting"), ("stopping", "stopping")):
        session(state, status)
        assert reason in state.voice_disabled
        state.pick("nuri")
        assert state.picked == ""
    session(state, "idle")
    state._apply(LabView(editor=True))
    assert "published revision" in state.voice_disabled
    state = lab_page(EDITOR, TESTER)
    lab_page.role["editor"] = False
    # A changed role reads again before it accepts a choice.
    assert state.pick("nuri") is not None and state.picked == ""


def test_a_choice_outlives_an_unreadable_list_and_a_new_default(lab_page, lab):
    state = lab_page(EDITOR, TESTER)
    state.pick("nuri")
    lab_page(EDITOR, TESTER, fetch_status=unreadable)
    # The next test, the picker and the Session tab agree on the published voice.
    assert (state.choice, state.voice_value, state.voice_name) == (
        "",
        PUBLISHED,
        "Published voice",
    )
    assert "Tests use the published voice" in state.voice_note
    assert state.facts["test_only"] is False
    lab_page(EDITOR, TESTER)
    assert (state.choice, state.voice_name, state.voice_note) == ("nuri", "Nuri", "")

    # A test that began without the choice shows the voice it really uses, until it ends.
    session(state, "ready")
    assert (state.voice_name, state.choice) == ("Marin", "nuri")
    session(state, "ended")
    assert state.voice_name == "Nuri"

    lab_page(EDITOR, TESTER, read_active=nothing)
    lab_page(EDITOR, TESTER, read_active=published(lab, voice="nuri"))
    assert (state.own_voice, state.choice) == ("nuri", "nuri")
    lab_page(EDITOR, TESTER, read_active=published(lab, voice="marin"))
    assert (state.choice, state.voice_name) == ("nuri", "Nuri")


def test_a_choice_that_left_the_list_is_dropped_with_a_message(lab_page):
    async def shorter():
        return copy.deepcopy(STATUS) | {"supportedVoices": VOICES[:1]}

    state = lab_page(EDITOR, TESTER)
    state.pick("nuri")
    lab_page(EDITOR, TESTER, fetch_status=shorter)
    assert (state.picked, state.voice_name, state.voice_disabled) == ("", "Marin", "")
    assert "no longer available" in state.voice_note
    # The message stays until the next choice, and the voice doesn't return by itself.
    lab_page(EDITOR, TESTER)
    assert state.picked == "" and "no longer available" in state.voice_note
    state.pick("nuri")
    assert (state.choice, state.voice_note) == ("nuri", "")
    state.enter()
    assert state.picked == ""


def test_only_an_editor_receives_names_of_the_running_revision(lab_page, lab):
    document = asyncio.run(lab.repository.read_active())[0]

    def revision(number):
        agents = [agent | {"name": f"{agent['role']} {number}"} for agent in document["agents"]]
        tools = [{"toolId": "invoice-lookup", "name": f"Invoice lookup {number}"}]
        changes = {"revisionNumber": number, "agents": agents, "tools": tools}
        return document | {"id": f"revision-{number}"} | changes

    async def newest():
        return revision(2), "etag"

    async def by_id(identifier):
        return revision(int(identifier.removeprefix("revision-")))

    def shown(*roles, run=""):
        return lab_page(*roles, run=run, read_active=newest, read_revision=by_id)

    welcome = next(a["agentId"] for a in document["agents"] if a["role"] == "welcome")
    # Loaded before the start, so that the greeting already has its name.
    names = shown(EDITOR, TESTER).names
    assert (names["revisionId"], names["agents"][welcome]) == ("revision-2", "welcome 2")
    assert names["tools"] == {"invoice-lookup": "Invoice lookup 2"}
    names = shown(EDITOR, TESTER, run="revision-1").names
    assert (names["revisionId"], names["agents"][welcome]) == ("revision-1", "welcome 1")
    assert names["tools"] == {"invoice-lookup": "Invoice lookup 1"}
    assert len(names["agents"]) == len(document["agents"])

    # The same page after the editor role was taken away, and after all access was.
    state = shown(TESTER, run="revision-1")
    assert state.names["agents"] == state.names["tools"] == {}
    kept = str(state._run) + str(state._next)
    assert "welcome" not in kept and "Invoice" not in kept
    assert shown(EDITOR, TESTER, run="revision-1").names["agents"]
    state._clear()
    assert state.names == {"revisionId": "", "agents": {}, "tools": {}}
