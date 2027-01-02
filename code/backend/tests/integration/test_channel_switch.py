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
from tests.doubles import ContainerDouble
from tests.integration.test_voice_delegation_context import delegate, say, voice
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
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
