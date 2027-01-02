"""A call goes on by text with everything that was understood (feature 121)."""

import asyncio
import json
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
    wait_for,
)
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.doubles import LOOKUP, ContainerDouble, parse_sse
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_voice_delegation_context import delegate, say, voice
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
    assert len(store.records) == (answer == "loses its answer")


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
