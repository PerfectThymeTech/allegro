"""A call goes on by text with everything that was understood (feature 121)."""

import asyncio
import base64
import json
import struct
import threading
from datetime import datetime
from functools import partial
from types import SimpleNamespace

import pytest
from azure.cosmos.exceptions import CosmosHttpResponseError

from caller_runtime.adapters.text_history_repository import TextHistoryRepository
from caller_runtime.domain.shared_history import HistoryEntry
from caller_runtime.services.admission import AdmissionError
from caller_runtime.services.conversation_policy import ConversationPolicy
from tests.contract.test_text_endpoint import FIRST_REPLY, PATH, REPLY
from tests.contract.test_voice_endpoint import (
    WORKLOAD,
    authority_slots,
    greeting_events,
    hold_greeting,
    next_event,
    provider_event,
    release_model,
    wait_for,
)
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.doubles import LOOKUP, ContainerDouble, parse_sse
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_voice_delegation_context import delegate, say, voice
from tests.integration.test_voice_session_end import (
    GOODBYE,
    caller_says,
    past_the_question,
    said,
    settle,
    speak,
    start,
)
from tests.record_doubles import RecordStore
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

TTL = 86400


class Store(ContainerDouble):
    """A store that can lose its answer, refuse or hang, with a hook that runs during a write."""

    def __init__(self, answer="confirms", during=None):
        super().__init__(partition_field="ownerKey")
        self.answer, self.during, self.writes = answer, during, 0

    async def _write(self, operation):
        self.writes += 1
        if self.during is not None:
            await self.during(self.writes)
        if self.answer == "refuses":
            raise CosmosHttpResponseError(status_code=403)
        if self.answer == "hangs":
            await asyncio.Event().wait()
        written = await operation()
        if self.answer == "loses its answer":
            raise CosmosHttpResponseError(status_code=408)
        return written

    async def create_item(self, body, **keywords):
        return await self._write(partial(super().create_item, body, **keywords))

    async def replace_item(self, item, body, **keywords):
        return await self._write(partial(super().replace_item, item, body, **keywords))


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def call(live_case, text_execution_case):
    """A call after one spoken exchange, and a way to save it for text."""
    from caller_runtime.services.channel_switch import ChannelSwitch

    controller, segment, socket = await voice(live_case, text_execution_case)
    await say(controller, "caller", "My name is Ada.", 0, 200)
    await say(controller, "assistant", "Nice to meet you.", 300, 500)
    await say(controller, "caller", "And my", 600, 700)

    async def save(store):
        history = TextHistoryRepository(
            container=store, ttl_seconds=TTL, utc_now=controller.utc_now
        )
        switch = ChannelSwitch(history=lambda: history, utc_now=controller.utc_now)
        return await switch.save(controller)

    yield SimpleNamespace(controller=controller, segment=segment, socket=socket, save=save)
    await segment.close()
    await text_execution_case[-1].close()


def spoken(document):
    return [
        (entry["kind"], entry["content"], entry["delivery"])
        for entry in document["entries"]
        if entry["kind"] in {"caller_speech", "assistant_speech"}
    ]


@pytest.mark.anyio
async def test_the_copy_has_everything_that_was_understood(call):
    store = Store()
    identifier = await call.save(store)
    slot = call.controller.policy.slot
    document = store.records[identifier]
    assert spoken(document) == [
        ("caller_speech", "My name is Ada.", "transcribed"),
        ("assistant_speech", "Nice to meet you.", "transcribed"),
        ("caller_speech", "And my", "partial"),
    ]
    assert document["ttl"] == TTL
    assert document["ownerKey"] == slot.actor_key
    assert document["policyHash"] == slot.policy_hash
    assert document["continuedFrom"] == slot.session_id
    assert document["activeAgentId"] == slot.active_agent_id
    assert all(entry["atMs"] is None for entry in document["entries"])
    # The call itself isn't touched: its half sentence goes on.
    await say(call.controller, "caller", " order?", 700, 800)
    assert call.controller._open_speech[2] == ["And my", " order?"]


@pytest.mark.anyio
@pytest.mark.parametrize("answer", ["loses its answer", "refuses", "hangs"])
async def test_only_a_confirmed_write_is_a_switch(call, monkeypatch, answer):
    from caller_runtime.services import channel_switch

    monkeypatch.setattr(channel_switch, "SWITCH_SECONDS", 0.05)
    store = Store(answer)
    with pytest.raises(channel_switch.SwitchFailed) as failed:
        await call.save(store)
    assert failed.value.may_be_kept is True
    assert (store.writes, [c for c in store.calls if c[0] == "read"]) == (1, [])
    # A copy that a failed try left expires like every text conversation (FR-011).
    kept = [document["ttl"] for document in store.records.values()]
    assert kept == ([TTL] if answer == "loses its answer" else [])


@pytest.mark.anyio
@pytest.mark.parametrize("limit", ["context", "entries", "no store"])
async def test_a_conversation_that_cannot_be_stored_writes_nothing(call, limit):
    from caller_runtime.services.channel_switch import ChannelSwitch, SwitchFailed

    store, history = Store(), call.controller.history
    if limit == "context":
        for number in range(5):
            history.record_assistant_speech("x" * 60_000, at_ms=500 + number)
    elif limit == "entries":
        while len(history.entries) < 2048:
            history.record_assistant_speech("x", at_ms=500)
    else:

        def missing():
            raise AdmissionError("history_unavailable")

        call.save = lambda _store: ChannelSwitch(
            history=missing, utc_now=call.controller.utc_now
        ).save(call.controller)
    with pytest.raises(SwitchFailed) as failed:
        await call.save(store)
    assert failed.value.may_be_kept is False
    assert store.calls == []


def item_entry(controller, kind, content, **fields):
    controller._item_entries.append(
        HistoryEntry(kind=kind, content=content, agent_id="agent-billing", at_ms=650, **fields)
    )


@pytest.mark.anyio
@pytest.mark.parametrize("new", ["word", "tool result", "handover", "request"])
async def test_something_new_during_the_write_is_written_again_to_the_same_document(
    call, monkeypatch, new
):
    controller = call.controller

    async def during(write):
        if write > 1:
            return
        if new == "word":
            await say(controller, "caller", " order?", 700, 800)
        elif new == "tool result":
            fields = {"name": "public_lookup", "call_id": "call_1"}
            item_entry(controller, "tool_call", "{}", **fields)
            item_entry(controller, "tool_result", '{"status":"shipped"}', **fields)
        elif new == "handover":
            monkeypatch.setattr(
                type(controller.policy), "pending_destination", property(lambda _self: "billing")
            )
        else:
            await delegate(controller, call.segment, call.socket, 800, "And my order?")

    store = Store(during=during)
    identifier = await call.save(store)
    assert ([c[0] for c in store.calls], list(store.records)) == (
        ["create", "replace"],
        [identifier],
    )
    document = store.records[identifier]
    if new == "word":
        assert spoken(document)[-1] == ("caller_speech", "And my order?", "partial")
    elif new == "tool result":
        assert '{"status":"shipped"}' in [e["content"] for e in document["entries"]]
    elif new == "handover":
        assert document["pendingDestination"] == "billing"
    else:
        assert document["entries"][-1]["state"] == "failed"


@pytest.mark.anyio
async def test_a_word_that_was_accepted_but_is_not_in_the_history_yet_is_new(call, monkeypatch):
    controller = call.controller
    renew, held, go_on, saying = controller._renew_idle, asyncio.Event(), asyncio.Event(), []

    async def slow(generation):
        held.set()
        await go_on.wait()
        await renew(generation)

    monkeypatch.setattr(controller, "_renew_idle", slow)

    async def during(write):
        if write == 1:
            word = {
                "type": "session.input_transcript.delta",
                "delta": " order?",
                "start_ms": 700,
                "end_ms": 800,
            }
            saying.append(
                asyncio.create_task(
                    controller.accept_transcript(word, generation=1, input_audio_accepted=True)
                )
            )
            await held.wait()
            asyncio.get_running_loop().call_soon(go_on.set)

    store = Store(during=during)
    identifier = await call.save(store)
    await saying[0]
    assert store.writes == 2
    assert spoken(store.records[identifier])[-1] == ("caller_speech", "And my order?", "partial")


@pytest.mark.anyio
async def test_more_of_the_sentence_that_the_agent_is_saying_is_not_new(call):
    controller = call.controller
    await say(controller, "assistant", "Let me", 900, 950)

    async def during(write):
        await say(controller, "assistant", " look.", 950, 990)

    store = Store(during=during)
    identifier = await call.save(store)
    assert store.writes == 1
    assert spoken(store.records[identifier])[-1] == ("assistant_speech", "Let me", "transcribed")


@pytest.mark.anyio
async def test_a_call_that_never_rests_fails_after_the_limit_for_everything(call, monkeypatch):
    from caller_runtime.services import channel_switch

    monkeypatch.setattr(channel_switch, "SWITCH_SECONDS", 0.1)

    async def during(write):
        await asyncio.sleep(0)
        await say(call.controller, "caller", " more", 700 + write, 701 + write)

    store = Store(during=during)
    with pytest.raises(channel_switch.SwitchFailed) as failed:
        await call.save(store)
    assert failed.value.may_be_kept is True
    assert store.writes > 1
    assert [document["ttl"] for document in store.records.values()] == [TTL]


@pytest.mark.anyio
async def test_an_open_request_and_its_running_tool_are_named(call, monkeypatch):
    controller = call.controller
    await delegate(controller, call.segment, call.socket, 700, "And my order?")
    store = Store()
    identifier = await call.save(store)
    note = store.records[identifier]["entries"][-1]
    assert (note["kind"], note["state"]) == ("progress", "failed")
    assert "was not answered" in note["content"]
    item = controller.queue.take(now=controller.utc_now())
    controller._current_item = item
    controller._running_tool = (item, "public_lookup")
    identifier = await call.save(store)
    note = store.records[identifier]["entries"][-1]
    assert "public_lookup" in note["content"] and "may have finished" in note["content"]
    # A tool of an earlier request isn't named.
    controller._running_tool = (object(), "public_lookup")
    assert "public_lookup" not in controller.spoken_copy().entries[-1].content


@pytest.mark.anyio
async def test_two_presses_store_two_documents_and_the_second_has_what_was_said_since(call):
    store = Store("loses its answer")
    from caller_runtime.services.channel_switch import SwitchFailed

    with pytest.raises(SwitchFailed):
        await call.save(store)
    (first,) = store.records
    await say(call.controller, "caller", " order?", 700, 800)
    store.answer = "confirms"
    second = await call.save(store)
    assert second != first
    assert spoken(store.records[second])[-1][1] == "And my order?"
    assert "order?" not in json.dumps(store.records[first])


@pytest.mark.anyio
async def test_a_call_that_failed_is_not_copied(call):
    from caller_runtime.services.channel_switch import SwitchFailed

    call.controller._failed = True
    store = Store()
    with pytest.raises(SwitchFailed):
        await call.save(store)
    assert store.calls == []


WORDS = "My name is Ada."
WORKING_NOTE = (
    "The person's last request was not answered: the call ended first. The tool public_lookup "
    "was still running and may have finished. Check before using it again."
)


@pytest.fixture
def both(endpoint):
    """The runtime with both channels and a store of its own for conversations by text."""
    endpoint.store = Store()
    endpoint.runtime.history = TextHistoryRepository(
        container=endpoint.store, ttl_seconds=TTL, utc_now=endpoint.clock.utc_now
    )
    endpoint.controls["prepare"] = False

    def post(number, identifier, text="And my order?", actor="manager-1"):
        body = endpoint.message(number, actor, mode="text")
        body.pop("type")
        response = endpoint.client.post(
            f"https://runtime.fixture.example{PATH}",
            headers=WORKLOAD,
            json=body | {"text": text, "conversationId": identifier},
        )
        # The next turn of the same person needs the place again.
        wait_for(lambda: response.status_code != 200 or not authority_slots(endpoint))
        return response

    endpoint.post = post
    return endpoint


@pytest.fixture
def switched(both, runtime_revision_v2):
    """A stored call, as the switch writes it."""
    from caller_runtime.domain.conversation import owner_key

    now = both.clock.utc_now().isoformat()
    tool = {"agentId": "b-entry", "communityId": "beta", "callId": "call_1", "name": LOOKUP}
    both.store.records["spoken"] = {
        "id": "spoken",
        "ownerKey": owner_key(both.tenant, "manager-1"),
        "historyVersion": 2,
        "entries": [
            {
                "kind": "assistant_speech",
                "content": "Hello, I'm your digital assistant.",
                "delivery": "transcribed",
            },
            {"kind": "caller_speech", "content": WORDS, "delivery": "transcribed"},
            {"kind": "tool_call", "content": '{"inputs":{}}'} | tool,
            {"kind": "tool_result", "content": '{"status":"shipped"}'} | tool,
            {"kind": "progress", "content": WORKING_NOTE, "state": "failed"},
        ],
        "activeAgentId": "b-entry",
        "activeCommunityId": "beta",
        "pendingDestination": None,
        "createdAt": now,
        "updatedAt": now,
        "continuedFrom": "voice-session",
        "policyHash": runtime_revision_v2()["policyHash"],
        "ttl": 5,
        "_etag": '"etag-seed"',
    }
    both.stored = both.store.records["spoken"]
    return both


def test_the_agent_of_the_call_goes_on_by_text_and_knows_everything(switched, monkeypatch):
    runs = []

    async def capability(self, *arguments, **fields):
        runs.append(arguments)
        return {"status": "shipped"}

    monkeypatch.setattr(ConversationPolicy, "capability", capability)
    policy_hash = switched.stored["policyHash"]
    for number in (1, 2):
        response = switched.post(number, "spoken")
        assert response.status_code == 200
        events = parse_sse(response.text)
        # No greeting, and no second introduction: the call has said that it is an AI.
        assert "".join(data["text"] for kind, data in events if kind == "text.delta") == REPLY
        document = switched.store.records["spoken"]
        assert (document["policyHash"], document["continuedFrom"]) == (policy_hash, "voice-session")
        # Each message starts the time again, as in a typed conversation.
        assert document["ttl"] == TTL
    assert not switched.controls.get("greeting_requests")
    request = switched.requests[-1]
    assert request["instructions"].endswith("Synthetic prompt for b-entry")
    sent = json.dumps(request["input"])
    assert WORDS in sent and "may have finished" in sent
    outputs = [i["output"] for i in request["input"] if i.get("type") == "function_call_output"]
    assert outputs == ['{"status":"shipped"}']
    assert runs == []


def test_a_call_that_never_said_that_it_is_an_ai_says_it_by_text(switched):
    del switched.stored["entries"][0]
    events = parse_sse(switched.post(1, "spoken").text)
    said = "".join(data["text"] for kind, data in events if kind == "text.delta")
    assert said == FIRST_REPLY


def test_a_handover_in_progress_goes_on_by_text(switched, monkeypatch):
    restored = []
    monkeypatch.setattr(
        ConversationPolicy, "restore_pending", lambda self, pending: restored.append(pending)
    )
    switched.stored |= {
        "activeAgentId": "routing",
        "activeCommunityId": None,
        "pendingDestination": "beta",
    }
    assert switched.post(1, "spoken").status_code == 200
    assert restored == ["beta"]
    assert switched.requests[-1]["instructions"].endswith("Synthetic routing prompt")


@pytest.mark.parametrize("later", [False, True])
@pytest.mark.parametrize("other", ["person", "id", "version", "expired"])
def test_nobody_else_and_no_other_version_goes_on_with_it(switched, other, later):
    if later:
        assert switched.post(1, "spoken").status_code == 200
    asked = len(switched.requests)
    if other == "version":
        # Another version and a changed draft both have another fingerprint.
        switched.store.records["spoken"]["policyHash"] = "d" * 64
    elif other == "expired":
        switched.store.records.clear()
    response = switched.post(
        2,
        "unknown" if other == "id" else "spoken",
        actor="manager-2" if other == "person" else "manager-1",
    )
    assert response.status_code == 400
    assert response.json() == {
        "error": {"code": "invalid_request", "reason": "conversation_not_found"}
    }
    assert len(switched.requests) == asked
    wait_for(lambda: not authority_slots(switched))


def test_a_typed_conversation_without_a_fingerprint_goes_on_as_today(switched):
    del switched.stored["policyHash"], switched.stored["continuedFrom"]
    assert switched.post(1, "spoken").status_code == 200
    assert not {"policyHash", "continuedFrom"} & switched.store.records["spoken"].keys()


SPOKEN = "My name is Ada."


@pytest.fixture
def held(both):
    """The store of `both` waits in its first write until `release`."""
    entered, gate = threading.Event(), asyncio.Event()

    async def during(_write):
        entered.set()
        await gate.wait()

    async def release():
        gate.set()

    both.store.during = during
    both.saving = lambda: wait_for(entered.is_set)
    both.release_save = lambda: both.client.portal.call(release)
    return both


def called(endpoint, socket, **message):
    """A call that is ready. Only its start needs the check of the models."""
    endpoint.controls["prepare"] = True
    answer = start(endpoint, socket, **message)
    endpoint.controls["prepare"] = False
    return answer


def spoke(endpoint, socket, **message):
    """A call in which the person has said one sentence."""
    browser, provider = called(endpoint, socket, **message)
    wait_for(lambda: greeting_events(endpoint))
    caller_says(endpoint, SPOKEN)
    heard(socket, SPOKEN)
    return browser, provider


def heard(socket, text):
    while next_event(socket, "transcript.delta")["fragment"] != text:
        pass


def switch_events(endpoint):
    return [e for e in endpoint.runtime._telemetry.events if e["event"] == "test.switch"]


def stored_words(endpoint, identifier):
    return [words for _kind, words, _delivery in spoken(endpoint.store.records[identifier])]


def answered(endpoint, provider):
    """The next spoken request gets an answer, so the call still works (SC-003)."""
    created = {
        "type": "session.delegation.created",
        "delegation": {"id": "delegation-9", "type": "delegation", "target": "client"},
        "offset_ms": 90,
    }
    provider_event(endpoint, created)
    wait_for(lambda: any(e.get("delegation_id") == "delegation-9" for e in provider.sent))


def captured(endpoint, socket, **message):
    """A call in which the service has heard the person, so the words have a time."""
    browser, provider = called(endpoint, socket, **message)
    browser.capture()
    wait_for(lambda: any(e["type"] == "session.input_audio.append" for e in provider.sent))
    caller_says(endpoint, SPOKEN, end_ms=60)
    return browser


def test_a_switch_ends_the_call_and_the_person_goes_on_by_text(both):
    with both.connect() as socket:
        browser, _provider = spoke(both, socket)
        busy = both.post(2, None)
        assert busy.status_code == 503 and "manager_busy" in busy.text
        browser.command({"type": "switch"})
        events = browser.until_ended()
        ended = events[-1]
        assert (ended["type"], ended["code"], ended["cleanupStatus"]) == (
            "ended",
            "stopped",
            "complete",
        )
        closed = browser.closed()
        assert (closed.code, closed.reason) == (1000, "stopped")
    identifier = ended["conversationId"]
    assert list(both.store.records) == [identifier]
    # The page learns which agent goes on, also if a handover has just been stored.
    kept = both.store.records[identifier]
    (named,) = [event for event in events if event["type"] == "agent.changed"]
    assert (named["agentId"], named["communityId"]) == (
        kept["activeAgentId"],
        kept["activeCommunityId"],
    )
    assert not authority_slots(both)
    assert both.post(3, identifier).status_code == 200
    assert SPOKEN in json.dumps(both.requests[-1]["input"])
    (event,) = switch_events(both)
    assert (event["outcome"], event["kind"], event["measurement"]) == (
        "success",
        "text",
        "switch_seconds",
    )
    assert 0 <= float(event["value"]) < 4
    logged = json.dumps(both.runtime._telemetry.events)
    assert identifier not in logged and SPOKEN not in logged


@pytest.mark.parametrize("command", ["stop", "switch"])
def test_the_last_turn_is_timed_before_the_end_as_after_a_stop(both, command):
    with both.connect() as socket:
        browser = captured(both, socket, settings={"turnTiming": True})
        heard(socket, SPOKEN)
        speak(both, "Here you are.")
        while socket.receive().get("bytes") is None:
            pass
        browser.command({"type": command})
        kinds = [event["type"] for event in browser.until_ended()]
    assert kinds[-2:] == ["turn.timing", "ended"]


def test_a_call_that_still_cleans_up_sends_the_id_and_text_waits_for_the_place(both):
    hold_greeting(both, "Hello")
    with both.connect() as socket:
        browser, _provider = called(both, socket)
        wait_for(lambda: both.controls.get("greeting_requests"))
        browser.command({"type": "switch"})
        ended = browser.until_ended()[-1]
        assert (ended["type"], ended["cleanupStatus"]) == ("ended", "pending")
        assert "manager_busy" in both.post(2, ended["conversationId"]).text
        release_model(both)
        wait_for(lambda: not authority_slots(both))
    assert both.post(3, ended["conversationId"]).status_code == 200


@pytest.mark.parametrize("answer", ["loses its answer", "refuses", "hangs", "no store"])
def test_after_a_failed_switch_the_call_goes_on(both, monkeypatch, answer):
    from caller_runtime.services import channel_switch

    monkeypatch.setattr(channel_switch, "SWITCH_SECONDS", 0.2)
    both.store.answer = answer
    if answer == "no store":
        both.runtime.history = None
    with both.connect() as socket:
        browser, provider = spoke(both, socket)
        browser.command({"type": "switch"})
        failed = next_event(socket, "switch.failed")
        assert failed["mayBeKept"] is (answer != "no store")
        assert "conversationId" not in failed
        answered(both, provider)
        browser.command({"type": "stop"})
        assert "conversationId" not in browser.until_ended()[-1]
    (event,) = switch_events(both)
    assert (event["outcome"], event["measurement"]) == ("failure", "switch_seconds")
    assert float(event["value"]) >= 0


def test_words_that_arrive_directly_before_the_end_are_stored_too(held):
    with held.connect() as socket:
        browser, _provider = spoke(held, socket)
        browser.command({"type": "switch"})
        held.saving()
        caller_says(held, " And my order?", 60)
        heard(socket, " And my order?")
        held.release_save()
        ended = browser.until_ended()[-1]
    assert "".join(stored_words(held, ended["conversationId"])) == SPOKEN + " And my order?"


@pytest.mark.parametrize("way", ["stop", "lost"])
def test_a_call_that_ends_while_it_is_being_saved_ends_as_today(held, way):
    with held.connect() as socket:
        browser, _provider = spoke(held, socket)
        browser.command({"type": "switch"})
        held.saving()
        if way == "stop":
            browser.command({"type": "stop"})
            ended = browser.until_ended()[-1]
            assert (ended["code"], ended["cleanupStatus"]) == ("stopped", "complete")
            assert "conversationId" not in ended
        else:
            socket.close()
        wait_for(lambda: not authority_slots(held))
    # The words may be stored by then, so the logs name the switch that didn't work (FR-014).
    wait_for(lambda: switch_events(held))
    assert [e["outcome"] for e in switch_events(held)] == ["failure"]
    assert held.store.records == {}


@pytest.mark.parametrize("limit", ["inactivity", "time_limit"])
@pytest.mark.parametrize("pressed", ["before the end", "during the goodbye"])
def test_an_end_by_the_service_wins_over_the_switch(
    held, admission_case, monkeypatch, limit, pressed
):
    from caller_runtime.adapters.text_history_repository import MAX_BUDGET_SECONDS
    from caller_runtime.api import voice
    from caller_runtime.services import channel_switch

    monkeypatch.setattr(channel_switch, "SWITCH_SECONDS", MAX_BUDGET_SECONDS)
    held.controls["goodbye"] = GOODBYE
    clock = admission_case[3]
    with held.connect() as socket:
        browser, provider = called(held, socket)
        settle(held)
        if pressed == "before the end":
            browser.command({"type": "switch"})
            held.saving()
        if limit == "inactivity":
            past_the_question(held, clock, provider)
        else:
            monkeypatch.setattr(voice, "due", lambda *_arguments, **_options: limit)
        wait_for(lambda: said(provider, GOODBYE))
        if pressed == "during the goodbye":
            browser.command({"type": "switch"})
        else:
            held.release_save()
        speak(held, GOODBYE)
        events = browser.until_ended()
    assert (events[-1]["type"], events[-1]["code"]) == ("ended", limit)
    assert "conversationId" not in events[-1]
    (failed,) = [event for event in events if event["type"] == "switch.failed"]
    assert failed["mayBeKept"] is (pressed == "before the end")
    assert bool(held.store.writes) is (pressed == "before the end")


def test_an_end_that_the_service_has_only_decided_wins_too(held, monkeypatch):
    """Between the decision and the closed slot, a confirmed save doesn't switch any more."""
    from caller_runtime.api import voice
    from caller_runtime.services.admission import TestAdmissionService

    begin, reached, go_on = (
        TestAdmissionService.begin_closing,
        threading.Event(),
        asyncio.Event(),
    )

    async def slow(self, *arguments, **options):
        reached.set()
        await go_on.wait()
        return await begin(self, *arguments, **options)

    async def proceed():
        go_on.set()

    monkeypatch.setattr(TestAdmissionService, "begin_closing", slow)
    held.controls["goodbye"] = GOODBYE
    with held.connect() as socket:
        browser, provider = called(held, socket)
        settle(held)
        browser.command({"type": "switch"})
        held.saving()
        monkeypatch.setattr(voice, "due", lambda *_arguments, **_options: "time_limit")
        wait_for(reached.is_set)
        held.release_save()
        assert next_event(socket, "switch.failed")["mayBeKept"] is True
        held.client.portal.call(proceed)
        wait_for(lambda: said(provider, GOODBYE))
        speak(held, GOODBYE)
        ended = browser.until_ended()[-1]
    assert ended["code"] == "time_limit" and "conversationId" not in ended


def test_played_audio_is_credited_while_the_call_is_being_saved(held):
    frames, pcm = 0, base64.b64encode(b"\0\x10" * 480).decode()
    with held.connect() as socket:
        browser, _provider = spoke(held, socket)
        browser.command({"type": "switch"})
        held.saving()
        # More than fits without credit: the last frames wait until the first ones were played.
        for _ in range(60):
            provider_event(held, {"type": "session.output_audio.delta", "delta": pcm})
        while frames < 60:
            frame = socket.receive()
            if frame.get("bytes") is not None:
                frames += 1
                generation, sequence = struct.unpack(">II", frame["bytes"][1:9])
                browser.command(
                    {"type": "audio.played", "generation": generation, "audioSequence": sequence}
                )
            else:
                assert json.loads(frame["text"])["type"] != "error"
        held.release_save()
        assert browser.until_ended()[-1]["conversationId"] in held.store.records


def test_a_second_press_while_it_is_being_saved_is_ignored(held):
    with held.connect() as socket:
        browser, _provider = spoke(held, socket)
        browser.command({"type": "switch"})
        held.saving()
        browser.command({"type": "switch"})
        browser.command({"type": "ping", "nonce": "n1"})
        next_event(socket, "pong")
        held.release_save()
        events = browser.until_ended()
    assert "switch.failed" not in [event["type"] for event in events]
    assert list(held.store.records) == [events[-1]["conversationId"]]


def test_speech_during_the_greeting_skips_the_greeting_and_not_the_switch(held):
    hold_greeting(held, "Hello")
    with held.connect() as socket:
        browser, _provider = called(held, socket)
        wait_for(lambda: held.controls.get("greeting_requests"))
        browser.command({"type": "switch"})
        held.saving()
        caller_says(held, SPOKEN)
        heard(socket, SPOKEN)
        release_model(held)
        held.release_save()
        ended = browser.until_ended()[-1]
    assert stored_words(held, ended["conversationId"]) == [SPOKEN]


def test_a_switch_during_an_answer_names_the_open_request(both):
    with both.connect() as socket:
        browser = captured(both, socket)
        both.controls["stream_block"] = True
        created = {
            "type": "session.delegation.created",
            "delegation": {"id": "delegation-1", "type": "delegation", "target": "client"},
            "offset_ms": 60,
        }
        provider_event(both, created)
        wait_for(both.entered.is_set)
        browser.command({"type": "switch"})
        identifier = browser.until_ended()[-1]["conversationId"]
        release_model(both)
    note = both.store.records[identifier]["entries"][-1]
    assert note["state"] == "failed" and "was not answered" in note["content"]


def test_a_switch_right_after_a_stop_stores_nothing(both):
    with both.connect() as socket:
        browser, _provider = spoke(both, socket)
        browser.command({"type": "stop"})
        browser.command({"type": "switch"})
        assert "conversationId" not in browser.until_ended()[-1]
    assert both.store.calls == [] and switch_events(both) == []


def test_a_simulated_call_cannot_go_on_by_text(both):
    with both.connect() as socket:
        browser, _provider = spoke(both, socket, permit={"origin": "simulated_caller"})
        browser.command({"type": "switch"})
        assert next_event(socket, "switch.failed")["mayBeKept"] is False
        browser.command({"type": "stop"})
        browser.until_ended()
    assert both.store.calls == []


def test_the_callers_side_of_a_simulated_call_does_not_know_the_message():
    from caller_runtime.api.caller_voice import CallerWire
    from caller_runtime.api.voice import VoiceWire

    assert VoiceWire.COMMANDS.keys() - CallerWire.COMMANDS.keys() == {"switch"}


def test_a_call_without_a_switch_stores_nothing_and_ends_with_the_message_of_today(both):
    with both.connect() as socket:
        browser, _provider = spoke(both, socket)
        browser.command({"type": "stop"})
        ended = browser.until_ended()[-1]
    assert ended.keys() == {
        "type",
        "code",
        "cleanupStatus",
        "sessionId",
        "sequence",
        "generation",
        "correlationId",
    }
    assert both.store.calls == [] and switch_events(both) == []


@pytest.mark.parametrize(
    "event",
    [
        {"type": "switch.failed"},
        {"type": "switch.failed", "mayBeKept": "yes"},
        {"type": "switch.failed", "mayBeKept": True, "conversationId": "c-1"},
        {"type": "ended", "code": "stopped", "cleanupStatus": "complete", "conversationId": 7},
    ],
)
def test_the_messages_of_a_switch_have_a_closed_form(event):
    from caller_runtime.api.voice import server_control

    with pytest.raises(PermissionError):
        server_control(event)


@pytest.fixture
def recorded(both):
    """Both channels with their entries, as Conversations reads them."""

    async def order(sproc, *, partition_key, parameters, enable_script_logging):
        key, etag = parameters
        document = both.store.records[key]
        return {
            "current": document["_etag"] == etag,
            "saved": document.get("savedOrder"),
            "goodbye": document.get("goodbyeOrder"),
        }

    both.scripts.execute_stored_procedure = order

    def entry(identifier):
        both.client.portal.call(both.runtime.records.flush)
        return both.records._container.records.get(identifier)

    def go_on():
        """Hold a call and switch to text. Return the ids of the call and of the text."""
        with both.connect() as socket:
            browser, _provider = spoke(both, socket)
            browser.command({"type": "switch"})
            ended = browser.until_ended()[-1]
            browser.closed()
        return browser.ready["sessionId"], ended["conversationId"]

    both.entry, both.go_on = entry, go_on
    return both


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
def test_both_entries_name_each_other_and_the_text_starts_with_its_first_message(recorded):
    call, text = recorded.go_on()
    spoken = recorded.entry(call)
    assert (spoken["linkedId"], spoken["endReason"], spoken["channels"]) == (
        text,
        "stopped",
        ["voice"],
    )
    # Nobody has written yet, so only the call has an entry.
    assert recorded.entry(text) is None
    recorded.clock.advance(5)
    first = recorded.clock.utc_now()
    assert recorded.post(3, text).status_code == 200
    written = recorded.entry(text)
    assert (written["linkedId"], written["channels"]) == (call, ["text"])
    assert datetime.fromisoformat(written["startedAt"]) == first
    # It starts with the agent of the call, and neither entry has two channels.
    assert written["entryAgentId"] == spoken["currentAgentId"]
    assert spoken["switchCount"] == written["switchCount"] == 0
    recorded.clock.advance(5)
    assert recorded.post(4, text).status_code == 200
    again = recorded.entry(text)
    assert (again["startedAt"], again["linkedId"]) == (written["startedAt"], call)
    assert again["lastReplyAt"] > written["lastReplyAt"]


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
def test_a_first_message_that_fails_and_is_sent_again_is_one_entry(recorded):
    call, text = recorded.go_on()
    # The model asks for a tool that the agent doesn't have.
    recorded.controls["wire_actions"] = [("unknown_tool", {})]
    first = recorded.clock.utc_now()
    recorded.post(3, text)
    failed = recorded.entry(text)
    assert (failed["failedTurnCount"], failed["linkedId"]) == (1, call)
    recorded.clock.advance(5)
    assert recorded.post(4, text).status_code == 200
    entry = recorded.entry(text)
    assert datetime.fromisoformat(entry["startedAt"]) == first
    assert (entry["failedTurnCount"], entry["linkedId"]) == (1, call)
    assert len(entry["recent"]) == 2


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
def test_a_conversation_whose_typed_words_were_condensed_continues_its_entry(recorded):
    call, text = recorded.go_on()
    assert recorded.post(3, text).status_code == 200
    started = recorded.entry(text)["startedAt"]
    # A summary replaced everything that was said and typed.
    recorded.store.records[text]["entries"] = [
        {"kind": "condensed", "content": "Ada has an order."}
    ]
    recorded.clock.advance(5)
    assert recorded.post(4, text).status_code == 200
    entry = recorded.entry(text)
    assert (entry["startedAt"], entry["linkedId"], len(entry["recent"])) == (started, call, 2)


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
def test_a_call_and_a_typed_conversation_without_a_switch_name_no_other_entry(recorded):
    with recorded.connect() as socket:
        browser, _provider = spoke(recorded, socket)
        browser.command({"type": "stop"})
        browser.until_ended()
        browser.closed()
    assert "linkedId" not in recorded.entry(browser.ready["sessionId"])
    events = parse_sse(recorded.post(3, None).text)
    assert "linkedId" not in recorded.entry(events[0][1]["conversationId"])
