"""Authenticated chat and asynchronous, session-consistent record transitions."""

import asyncio
from copy import deepcopy
from datetime import timedelta
from time import monotonic_ns
from unittest.mock import AsyncMock

import pytest

from caller_runtime.adapters.record_repository import RecordExpired, RecordRepository
from caller_runtime.adapters.text_history_repository import HistoryOrder
from caller_runtime.domain.conversation import TextOrder
from caller_runtime.domain.records import FailedTurn, Handover, Record, Revision
from caller_runtime.services.conversation import ConversationExecutor
from caller_runtime.services.conversation_policy import ConversationPolicy
from caller_runtime.services.record_queries import live
from caller_runtime.services.record_writer import Observer, RecordWriter
from caller_runtime.services.text_conversation import TurnRecording
from caller_runtime.services.turn_timing import TurnTiming
from tests.contract.test_record_reads import read_latency
from tests.contract.test_text_endpoint import (
    admission_case as admission_case,
)
from tests.contract.test_text_endpoint import (
    authority_store as authority_store,
)
from tests.contract.test_text_endpoint import (
    endpoint as endpoint,
)
from tests.contract.test_text_endpoint import (
    open_conversation,
)
from tests.contract.test_text_endpoint import (
    reviewed_runtime_options as reviewed_runtime_options,
)
from tests.contract.test_text_endpoint import (
    signed_test_permit as signed_test_permit,
)
from tests.contract.test_text_endpoint import (
    text_execution_case as text_execution_case,
)
from tests.doubles import parse_sse
from tests.integration.test_turn_timing import clock as clock
from tests.integration.test_turn_timing import slow_model
from tests.record_doubles import RecordStore
from tests.unit.test_record_writer import start, waits, worker


@pytest.fixture
def anyio_backend():
    return "asyncio"


def identifier(response):
    events = parse_sse(response.text)
    assert response.status_code == 200 and events[0][0] == "conversation"
    return events[0][1]["conversationId"]


@pytest.mark.parametrize("extended", [False, True])
def test_disabled_turns_preserve_history_and_prior_order_without_new_evidence(endpoint, extended):
    endpoint.scripts.execute_stored_procedure = AsyncMock()
    assert endpoint.runtime.records is None and endpoint.runtime.status.writer is None
    key = identifier(endpoint.post(1))
    original = endpoint.history.records[key]
    assert "savedOrder" not in original and "goodbyeOrder" not in original
    if extended:
        original.update(savedOrder="b" * 32, goodbyeOrder="a" * 32)
    endpoint.controls["wire_actions"] = [("handover_2", {})]
    response = endpoint.post(2, conversationId=key)
    assert identifier(response) == key and parse_sse(response.text)[-1][0] == "text.completed"
    saved = endpoint.history.records[key]
    assert saved["ttl"] == original["ttl"] == 2_592_000
    assert saved["entries"][: len(original["entries"])] == original["entries"]
    assert len(saved["entries"]) > len(original["entries"])
    for field in ("savedOrder", "goodbyeOrder"):
        assert (field in saved) is extended and saved.get(field) == original.get(field)
    writes = [op for op, _, _ in endpoint.history.calls if op != "read"]
    assert writes == ["create", "replace"]
    for operation, _, options in endpoint.repository._container.calls:
        if operation == "replace":
            authority = options["body"]
            assert "releasedTurns" not in authority and "orderGapUntil" not in authority
            assert all("textOrder" not in slot for slot in authority["slots"])
    assert endpoint.runtime.status.last_call("text")[0] == "success"
    endpoint.scripts.execute_stored_procedure.assert_not_awaited()
    assert not any(
        event["event"].startswith("conversation_record.")
        for event in endpoint.application.state.telemetry.events
    )


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
def test_routed_answer_and_goodbye_have_distinct_outcomes(endpoint):
    endpoint.controls["wire_actions"] = [("handover_1", {})]
    routed = identifier(endpoint.post(1))
    endpoint.controls["wire_actions"] = [("handover_2", {})]
    goodbye = identifier(endpoint.post(2))
    endpoint.client.portal.call(endpoint.runtime.records.flush)
    records = endpoint.records._container.records
    assert records[routed]["firstCommunityId"] == "beta"
    assert records[routed]["currentAgentId"] == "b-entry"
    assert [h["path"] for h in records[routed]["handovers"]] == ["lifecycle", "routing"]
    assert records[routed]["facts"]["last_answer"]
    assert records[goodbye]["endReason"] == "goodbye"
    assert records[goodbye]["outcome"] == "ended_at_routing"
    assert identifier(endpoint.post(3, conversationId=goodbye)) == goodbye
    endpoint.client.portal.call(endpoint.runtime.records.flush)
    assert len(endpoint.records._versions[goodbye]) == 2
    assert endpoint.runtime.records.counts["late"] == 1


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
def test_reply_time_counts_answered_turns_but_no_greeting_or_failure(endpoint):
    records = endpoint.records._container.records

    def flushed(response):
        key = identifier(response)
        endpoint.client.portal.call(endpoint.runtime.records.flush)
        return key

    greeted = flushed(open_conversation(endpoint, 1))
    assert "latency" not in records[greeted]
    writes = len(endpoint.records._versions[greeted])
    # The conversation goes on; its greeting never becomes a turn.
    endpoint.clock.advance(1)
    assert flushed(endpoint.post(2, conversationId=greeted)) == greeted
    assert waits(records[greeted]) == {"reply": (1, 0)}
    assert len(endpoint.records._versions[greeted]) == 2 * writes
    endpoint.clock.advance(1)
    endpoint.controls["oversized"] = True
    assert flushed(endpoint.post(3, conversationId=greeted)) == greeted
    assert records[greeted]["failedTurns"]
    assert waits(records[greeted]) == {"reply": (1, 0)}


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
def test_a_known_text_wait_is_read_back(endpoint, text_execution_case, clock, monkeypatch):
    received = TurnTiming.text_received

    def admitted(timing, at):
        # The request arrived half a second before it was admitted.
        clock.now = at + 0.5
        received(timing, at)

    monkeypatch.setattr(TurnTiming, "text_received", admitted)
    slow_model(text_execution_case[-1], clock, 1.2)
    key = identifier(endpoint.post(1))
    assert len(endpoint.requests) == 1
    # From the request to the completed reply.
    wait = pytest.approx(1700, rel=0.1)
    assert read_latency(endpoint, key) == {
        "audible": None,
        "reply": {"turns": 1, "estimated": 0, "p50Ms": wait, "p95Ms": wait},
    }


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
@pytest.mark.parametrize("stale", [False, True])
def test_goodbye_in_history_fences_another_replica_before_final(endpoint, monkeypatch, stale):
    key = identifier(open_conversation(endpoint, 1))
    first = endpoint.runtime.records
    portal = endpoint.client.portal
    portal.call(first.flush)
    old = deepcopy(endpoint.history.records[key])
    pending = []
    enqueue = first.enqueue

    def hold(job):
        if job.reason == "goodbye":
            pending.append(job)
        else:
            enqueue(job)

    monkeypatch.setattr(first, "enqueue", hold)
    endpoint.clock.advance(1)
    endpoint.controls["wire_actions"] = [("handover_2", {})]
    assert identifier(endpoint.post(2, conversationId=key)) == key
    portal.call(first.flush)
    (final,) = pending
    assert final.observer.predecessors == (old["savedOrder"],)
    store = endpoint.records
    versions = store._versions[key]
    before = deepcopy(versions)
    marker = endpoint.history.records[key]["goodbyeOrder"]
    assert marker == final.observer.nonce
    assert endpoint.history.records[key]["ttl"] == 2_592_000
    if stale:

        async def old_read(**kwargs):
            return old

        monkeypatch.setattr(endpoint.history, "read_item", old_read)
    second = RecordWriter(
        RecordRepository(container=store.replica("second"), utc_now=endpoint.clock.utc_now),
        utc_now=endpoint.clock.utc_now,
    )
    portal.call(second.start)
    monkeypatch.setattr(endpoint.runtime, "records", second)
    try:
        endpoint.clock.advance(1)
        response = endpoint.post(3, conversationId=key)
        assert identifier(response) == key
        events = parse_sse(response.text)
        assert any(name == "text.completed" for name, _ in events)
        assert (events[-1][0] == "error") is stale  # Existing conditional-save conflict.
        portal.call(second.flush)
        assert second.counts["late"] == 1 and not second.counts["dropped"]
        assert versions == before and endpoint.history.records[key]["goodbyeOrder"] == marker
    finally:
        portal.call(second.close)
    portal.call(enqueue, final)
    portal.call(first.flush)
    assert len(versions) == len(before) + 1
    assert versions[-1].document["endReason"] == "goodbye"
    assert versions[-1].document["endedAt"] == final.at.isoformat(timespec="microseconds").replace(
        "+00:00", "Z"
    )


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
def test_competing_history_save_cannot_prove_stale_restored_position(endpoint, monkeypatch):
    portal = endpoint.client.portal
    writer = endpoint.runtime.records
    key = identifier(open_conversation(endpoint, 1))
    portal.call(writer.flush)
    stale = deepcopy(endpoint.history.records[key])
    endpoint.clock.advance(1)
    endpoint.controls["wire_actions"] = [("handover_1", {})]
    assert identifier(endpoint.post(2, conversationId=key)) == key
    portal.call(writer.flush)
    latest = deepcopy(endpoint.history.records[key])
    assert latest["savedOrder"] != stale["savedOrder"]
    assert latest["activeAgentId"] == "b-entry" and stale["activeAgentId"] == "routing"
    versions = deepcopy(endpoint.records._versions[key])

    async def stale_read(**kwargs):
        return stale

    monkeypatch.setattr(endpoint.history, "read_item", stale_read)
    endpoint.clock.advance(1)
    events = parse_sse(endpoint.post(3, conversationId=key).text)
    assert events[-1][0] == "error" and events[-1][1]["reason"] == "work_busy"
    portal.call(writer.flush)
    assert endpoint.history.records[key] == latest
    assert endpoint.records._versions[key] == versions
    assert writer.counts["unresolved"] == writer.counts["dropped"] == 1
    assert not writer.counts["late"]


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
def test_sticky_goodbye_proves_a_lost_save_after_a_later_turn_advances_history(
    endpoint, monkeypatch
):
    portal = endpoint.client.portal
    writer = endpoint.runtime.records
    key = identifier(open_conversation(endpoint, 1))
    portal.call(writer.flush)
    endpoint.clock.advance(1)
    endpoint.controls["wire_actions"] = [("handover_2", {})]
    save = endpoint.history.replace_item
    project = endpoint.scripts.execute_stored_procedure
    checking, advanced = asyncio.Event(), asyncio.Event()
    proofs = []

    async def held_projection(*args, **kwargs):
        checking.set()
        await advanced.wait()
        proof = await project(*args, **kwargs)
        proofs.append(proof)
        return proof

    async def lost(*args, **kwargs):
        await asyncio.wait_for(checking.wait(), 1)
        await save(*args, **kwargs)
        raise TimeoutError

    monkeypatch.setattr(endpoint.scripts, "execute_stored_procedure", held_projection)
    with monkeypatch.context() as patch:
        patch.setattr(endpoint.history, "replace_item", lost)
        response = endpoint.post(2, conversationId=key)
        assert parse_sse(response.text)[-1][0] == "error"
    marker = endpoint.history.records[key]["goodbyeOrder"]
    endpoint.clock.advance(1)
    assert identifier(endpoint.post(3, conversationId=key)) == key
    latest = endpoint.history.records[key]
    assert latest["goodbyeOrder"] == marker != latest["savedOrder"]
    portal.call(advanced.set)
    portal.call(writer.flush)
    assert proofs[0] == {"current": False, "saved": latest["savedOrder"], "goodbye": marker}
    versions = endpoint.records._versions[key]
    assert len(versions) == 4
    assert versions[-1].document["endReason"] == "goodbye"
    assert versions[-1].document["turnId"] == marker
    assert writer.counts["late"] == 1 and not writer.counts["dropped"]


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
@pytest.mark.parametrize("new", [False, True])
@pytest.mark.parametrize("proof", ["confirmed", "transient", "unavailable"])
def test_lost_goodbye_save_response_requires_primary_proof(endpoint, monkeypatch, new, proof):
    portal = endpoint.client.portal
    writer = endpoint.runtime.records
    key = None if new else identifier(open_conversation(endpoint, 1))
    portal.call(writer.flush)
    endpoint.clock.advance(1)
    endpoint.controls["wire_actions"] = [("handover_2", {})]
    operation = "create_item" if new else "replace_item"
    save = getattr(endpoint.history, operation)
    scripts = endpoint.scripts
    project = scripts.execute_stored_procedure
    calls = []
    writes = []

    async def lost(*args, **kwargs):
        await writer.flush()  # The earlier running check cannot prove this later save.
        writes.append(await save(*args, **kwargs))
        raise TimeoutError

    async def project_after_loss(*args, **kwargs):
        if writes:
            calls.append(kwargs["parameters"][0])
            if proof == "unavailable" or (proof == "transient" and len(calls) == 1):
                raise TimeoutError
        return await project(*args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(endpoint.history, operation, lost)
        patch.setattr(scripts, "execute_stored_procedure", project_after_loss)
        response = endpoint.post(2, **({} if new else {"conversationId": key}))
        key = identifier(response)
        assert parse_sse(response.text)[-1][0] == "error"
        portal.call(writer.flush)
    assert len(writes) == 1 and writes[0]["goodbyeOrder"] == writes[0]["savedOrder"]
    assert calls == [key] * (1 if proof == "confirmed" else 2)
    versions = endpoint.records._versions[key]
    final = versions[-1].document
    assert not final["failedTurns"]
    if proof == "unavailable":
        assert final["status"] == "active"
        assert writer.counts["unresolved"] == writer.counts["dropped"] == 1
    else:
        assert final["endReason"] == "goodbye" and final["turnId"] == writes[0]["goodbyeOrder"]
        assert not writer.counts["dropped"]
        before = deepcopy(versions)
        assert identifier(endpoint.post(3, conversationId=key)) == key
        portal.call(writer.flush)
        assert versions == before and writer.counts["late"] == 1


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
@pytest.mark.parametrize("stage", ["before_reply", "saving", "save_failure"])
def test_disconnect_and_background_goodbye_share_one_decision(endpoint, monkeypatch, stage):
    portal = endpoint.client.portal
    writer = endpoint.runtime.records
    key = identifier(open_conversation(endpoint, 1))
    portal.call(writer.flush)
    endpoint.clock.advance(1)
    endpoint.controls["wire_actions"] = [("handover_2", {})]
    recording = TurnRecording()
    attach = TurnRecording.attach
    replace = endpoint.history.replace_item

    def capture(self, observer):
        nonlocal recording
        recording = self
        attach(self, observer)
        if stage == "before_reply":
            self.disconnect()

    async def during_save(*args, **kwargs):
        recording.disconnect()
        endpoint.clock.advance(1)
        if stage == "save_failure":
            endpoint.history.conflict_on_replace = True
        return await replace(*args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(TurnRecording, "attach", capture)
        if stage != "before_reply":
            patch.setattr(endpoint.history, "replace_item", during_save)
        assert identifier(endpoint.post(2, conversationId=key)) == key
    portal.call(writer.flush)
    assert recording.disconnected
    row = endpoint.records._container.records[key]
    marker = endpoint.history.records[key].get("goodbyeOrder")
    if stage == "saving":
        assert marker == row["turnId"] and row["endReason"] == "goodbye"
        assert not row["failedTurns"]
    else:
        assert marker is None and row["status"] == "active" and not row["running"]
        assert row["failedTurns"] == [{"offsetMs": 1000, "code": "lost_client"}]
    endpoint.history.conflict_on_replace = False
    endpoint.clock.advance(1)
    assert identifier(endpoint.post(3, conversationId=key)) == key
    portal.call(writer.flush)
    after = endpoint.records._container.records[key]
    assert writer.counts["late"] == int(stage == "saving")
    assert (after == row) is (stage == "saving")
    assert not writer.counts["dropped"]


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
def test_effective_ids_and_failures_do_not_change_chat(endpoint):
    store = endpoint.records
    first = identifier(open_conversation(endpoint, 1))
    # The fixture refuses the greeting, so the caller receives the runtime's fallback.
    endpoint.client.portal.call(endpoint.runtime.records.flush)
    assert store._container.records["model:text"]["lastCallOutcome"] == "failure"
    endpoint.clock.advance(1)
    second = identifier(endpoint.post(2))
    endpoint.client.portal.call(endpoint.runtime.records.flush)
    assert set(store._container.records) == {first, second, "model:text"}
    assert endpoint.runtime.status.last_call("text")[0] == "success"
    assert not store._container.records[first]["running"]
    assert endpoint.post(3, actor="foreign", conversationId=second).status_code != 200
    legacy = endpoint.history.records[first]
    for field in ("historyVersion", "entries", "pendingDestination"):
        legacy.pop(field)
    legacy["turns"] = [{"role": "user", "content": "old-private-question"}]
    fresh = identifier(endpoint.post(4, conversationId=first))
    assert fresh != first
    endpoint.controls["oversized"] = True
    response = endpoint.post(5, conversationId=second)
    assert parse_sse(response.text)[-1][0] == "error"
    endpoint.client.portal.call(endpoint.runtime.records.flush)
    assert set(store._container.records) == {first, second, fresh, "model:text"}
    assert len(store._versions["model:text"]) == 1
    assert len(store._versions[first]) == 2
    failed = store._container.records[second]
    assert failed["status"] == "active" and not failed["running"]
    assert failed["failedTurns"][-1]["code"] == "upstream_unavailable"
    assert "private-question" not in str(store._container.records)


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
def test_open_uses_greeting_completion_not_later_welcome_handover(endpoint, monkeypatch):
    endpoint.controls["greeting"] = "Welcome! How can I help?"
    leave = ConversationExecutor.leave_welcome
    completed_at = endpoint.clock.utc_now()

    async def delayed(*args, **kwargs):
        endpoint.clock.advance(2)
        return await leave(*args, **kwargs)

    monkeypatch.setattr(ConversationExecutor, "leave_welcome", delayed)
    key = identifier(open_conversation(endpoint, 1))
    writer = endpoint.runtime.records
    endpoint.client.portal.call(writer.flush)
    row = endpoint.records._container.records[key]
    assert row["currentAgentId"] == "routing"
    assert row["lastReplyAt"] == completed_at.isoformat(timespec="microseconds").replace(
        "+00:00", "Z"
    )
    endpoint.clock.advance(row["idleSeconds"] - 2)
    endpoint.client.portal.call(writer.sweep)
    endpoint.client.portal.call(writer.flush)
    ended = endpoint.records._container.records[key]
    assert ended["endedAt"] == row["lastReplyAt"] and ended["lengthSeconds"] == 0


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
@pytest.mark.parametrize("restore", ["valid", "invalidated", "failed"])
def test_running_continuation_uses_restored_position(endpoint, monkeypatch, restore):
    endpoint.controls["wire_actions"] = [("handover_1", {})]
    key = identifier(endpoint.post(1))
    endpoint.client.portal.call(endpoint.runtime.records.flush)
    endpoint.clock.advance(1)
    if restore == "invalidated":
        endpoint.history.records[key]["activeAgentId"] = "removed"
    elif restore == "failed":

        async def fail(*args):
            raise PermissionError("handover_not_allowed")

        monkeypatch.setattr(ConversationPolicy, "restore_position", fail)
    positions = []
    submit = ConversationExecutor.submit_text

    async def paused(controller, *args):
        await endpoint.runtime.records.flush()
        repo = RecordRepository(
            container=endpoint.records.replica("reader"), utc_now=endpoint.clock.utc_now
        )
        positions.extend(
            row for row in (await live(repo, endpoint.clock.utc_now)).data if row["id"] == key
        )
        return await submit(controller, *args)

    monkeypatch.setattr(ConversationExecutor, "submit_text", paused)
    endpoint.post(2, conversationId=key)
    endpoint.client.portal.call(endpoint.runtime.records.flush)
    first, _, running, waiting = [v.document for v in endpoint.records._versions[key]]
    assert running["running"] and not waiting["running"]
    assert running["entryAgentId"] == first["entryAgentId"] == "welcome"
    if restore == "failed":
        assert not positions and waiting["failedTurnCount"] == 1
    else:
        (position,) = positions
        expected = ("b-entry", "beta") if restore == "valid" else ("welcome", None)
        assert (position["currentAgentId"], position["currentCommunityId"]) == expected


@pytest.mark.anyio
@pytest.mark.parametrize("reason", ["idle", "runtime_restart"])
@pytest.mark.parametrize("race", ["unswept", "competing", "early", "retry"])
async def test_reopen_commits_one_due_final_before_running(reason, race):
    store = RecordStore()
    clock = store.clock
    now = clock.utc_now
    replica = store.replica("turn")
    repo = RecordRepository(container=replica, utc_now=now)
    original = start(store, "chat", "text")
    clock.advance(4)
    prior = original.wait(now(), original.facts) if reason == "idle" else original.checkpoint(now())
    await repo.save(prior, mutation_id="a" * 32)
    clock.advance(29 if race == "early" else 30)
    admitted = start(store, "chat", "text")
    if race == "early":
        clock.advance(1)
    if race == "retry":
        replica.failures.append(429)
    attempts = []
    replace = replica.replace_item
    async with worker(store, "sweep") as sweeper, RecordWriter(repo, utc_now=now) as writer:

        async def competing(**kwargs):
            attempts.append(asyncio.get_running_loop().time())
            if race == "competing" and len(attempts) == 1:
                await sweeper.sweep()
                await sweeper.flush()
            return await replace(**kwargs)

        replica.replace_item = competing
        turn = writer.begin(admitted, new=False)
        await writer.flush()
        clock.advance(3)
        turn.end("goodbye")
        await writer.flush()
        assert not writer.counts["dropped"]
        assert writer.counts["retry"] == int(race in ("competing", "retry"))
        assert writer.counts["written"] + sweeper.counts["written"] == (2 if race == "early" else 3)
    versions = [v.document for v in store._versions["chat"]]
    assert len(attempts) == len(versions) - 1 + int(race == "retry")
    assert all(b - a >= 0.095 for a, b in zip(attempts, attempts[1:], strict=False))
    assert len({v["mutationId"] for v in versions}) == len(versions)
    _, *finals, running, goodbye = versions
    assert running["status"] == "active" and running["running"]
    assert goodbye["endReason"] == "goodbye"
    if race == "early":
        assert not finals and not running["reopenCount"]
        assert goodbye["lengthSeconds"] == 37
    else:
        (final,) = finals
        assert final["status"] == "ended" and final["endReason"] == reason
        assert final["lengthSeconds"] == 4 and running["reopenCount"] == 1
        assert goodbye["lengthSeconds"] == 7


@pytest.mark.anyio
async def test_visible_transitions_reopen_on_other_replica_and_never_after_goodbye():
    store = RecordStore()
    clock = store.clock
    a, b = store.replica("a"), store.replica("b")
    a.commit_delay = 0.5
    a.propagation_delay = 0.25
    dispatched, committed = asyncio.Event(), asyncio.Event()
    write = a._write

    async def observed(*args, **kwargs):
        dispatched.set()
        result = await write(*args, **kwargs)
        committed.set()
        return result

    a._write = observed
    reader = RecordRepository(container=b, utc_now=clock.utc_now)
    revision = Revision(id="r1", number=1)

    def turn():
        return Record.start(
            id="chat",
            at=clock.utc_now(),
            revision=revision,
            channel="text",
            entry_agent_id="welcome",
            idle_seconds=30,
        )

    async with RecordWriter(
        RecordRepository(container=a, utc_now=clock.utc_now), utc_now=clock.utc_now
    ) as writer:
        observer = writer.begin(turn(), new=True)
        observer.waiting()
        for index in range(2):
            await asyncio.wait_for(dispatched.wait(), 1)
            dispatched.clear()
            before = await reader.load("chat")
            assert before.record.running if index else before is None
            clock.advance(0.5)
            await asyncio.wait_for(committed.wait(), 1)
            committed.clear()
            assert await reader.load("chat") == before
            clock.advance(0.25)
            assert (await reader.load("chat")).record.running is (index == 0)
    revision = Revision(id="r2", number=2)
    async with RecordWriter(reader, utc_now=clock.utc_now) as writer:
        for _ in range(2):
            clock.advance(30)
            writer.begin(turn(), new=False).waiting()
            await writer.flush()
        writer.begin(turn(), new=False).end("goodbye")
        await writer.flush()
        ended = await reader.load("chat")
        assert ended.record.reopen_count == 2 and ended.record.end_reason == "goodbye"
        assert ended.record.revisions_used[-1] == revision
        writer.begin(turn(), new=False).waiting()
        await writer.flush()
        assert await reader.load("chat") == ended and writer.counts["late"] == 1


@pytest.mark.anyio
@pytest.mark.parametrize("terminal", [False, True], ids=["active", "goodbye"])
async def test_delayed_older_turn_contributes_without_reverting_latest_state(terminal):
    store = RecordStore()
    now = store.clock.utc_now
    repo = RecordRepository(container=store.replica("reader"), utc_now=now)

    def admission(number):
        return Record.start(
            id="chat",
            channel="text",
            at=now(),
            entry_agent_id="routing",
            revision=Revision(id=f"r{number}", number=number),
        )

    def visit(turn, community):
        turn.delta = turn.delta.add_handover(
            Handover(
                fromAgentId="routing",
                toAgentId=community,
                communityId=community,
                path="routing",
                result="applied",
                offsetMs=turn.offset(),
            )
        )

    async with worker(store, "early") as early, worker(store, "later") as later:
        original = early.begin(admission(1), new=True)
        for _ in range(256):
            original.tool("tool", "lookup", monotonic_ns(), "ok")
        original.waiting()
        await early.flush()
        store.clock.advance(10)
        first_visit_at = now()
        # Delay even the earlier running write until the later replica commits its turn.
        first = Observer(early, admission(2), None)
        visit(first, "billing")
        first.tool("billing-tool", "lookup", monotonic_ns(), "ok")
        store.clock.advance(2)
        second = later.begin(admission(3), new=False)
        visit(second, "sales")
        store.clock.advance(1)
        if terminal:
            await later.flush()
            second.predecessors = (first.nonce,)
            second.end("goodbye")
            await asyncio.sleep(0)
        else:
            second.waiting()
            await later.flush()
        newest = (await repo.load("chat")).record
        if terminal:
            assert newest.running and newest.status == "active"
        else:
            assert (
                newest.first_community_id == "sales" and newest.truncated and not newest.handovers
            )

        first.restored("billing", "billing")
        first.waiting()
        await early.flush()
        await later.flush()
        merged = (await repo.load("chat")).record
        assert merged.first_community_id == "billing" and merged.truncated and not merged.handovers
        assert merged.first_community_offset_ms == (
            first_visit_at - merged.started_at
        ) // timedelta(milliseconds=1)
        assert merged.current_community_id == "sales"
        assert [revision.id for revision in merged.revisions_used] == ["r1", "r2", "r3"]
        assert merged.tool_call_count == 257 and merged.handover_count == 2
        if terminal:
            assert merged.end_reason == "goodbye" and merged.ended_at == now()
            assert merged.length_seconds == 13 and merged.outcome == "unresolved"
            versions = store._versions["chat"]
            assert [v.document["endReason"] for v in versions if "endReason" in v.document] == [
                "goodbye"
            ]
            assert versions[-1].document["toolCallCount"] == 257
            committed = await repo.load("chat")
            count = len(versions)
            store.clock.advance(1)
            early.begin(admission(4), new=False).waiting()
            await early.flush()
            assert len(versions) == count and await repo.load("chat") == committed
            assert early.counts["late"] == 1
            store.deletion_delay = 10
            store.clock.advance((committed.expires_at - now()).total_seconds())
            with pytest.raises(RecordExpired):
                await repo.load("chat")
        else:
            assert (merged.status, merged.ended_at, merged.length_seconds, merged.outcome) == (
                newest.status,
                newest.ended_at,
                newest.length_seconds,
                newest.outcome,
            )
            assert not early.counts["late"]


@pytest.mark.anyio
@pytest.mark.parametrize("legacy", [False, True])
async def test_slower_replica_uses_authority_order_and_preserves_legacy_time_order(legacy):
    store = RecordStore()
    clock = store.clock
    old = TextOrder(key="chat", nonce="1" * 32, predecessors=())
    new = TextOrder(key="chat", nonce="2" * 32, predecessors=() if legacy else (old.nonce,))
    async with worker(store, "fast") as fast, worker(store, "slow") as slow:
        initial = start(store, "chat", "text")
        first = fast.begin(initial, new=True, order=None if legacy else old)
        first.position("billing", "billing")
        first.waiting("lost_client")
        await fast.flush()
        observed = initial.started_at + timedelta(seconds=1 if legacy else -1)
        next_turn = initial.model_copy(update={"started_at": observed})
        second = slow.begin(next_turn, new=False, order=new, restoring=True)
        second.restored("routing", None)
        await slow.flush()
        running = store._container.records["chat"]
        assert running["running"] and running["turnId"] == new.nonce
        assert running["currentAgentId"] == "routing" and not running["facts"]["failed"]
        clock.advance(2)
        second.answered(community=True)
        second.end("goodbye")
        await slow.flush()
        final = store._container.records["chat"]
        assert final["endReason"] == "goodbye" and final["outcome"] == "resolved"
        assert final["failedTurnCount"] == 1 and final["lengthSeconds"] == 2
        assert not slow.counts["dropped"]
        third = TextOrder(key="chat", nonce="3" * 32, predecessors=())
        fast.begin(next_turn, new=False, order=third).waiting()
        await fast.flush()
        assert fast.counts["late"] == 1
        assert store._container.records["chat"] == final


@pytest.mark.anyio
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("truncated", [False, True])
@pytest.mark.parametrize("bridged", [False, True], ids=["real_reopen", "false_reopen"])
async def test_reopened_interval_is_independent_of_replica_order(reverse, truncated, bridged):
    store = RecordStore()
    clock = store.clock
    origin = clock.utc_now()
    async with worker(store, "early") as early, worker(store, "later") as later:
        initial = early.begin(start(store, "chat", "text"), new=True)
        if truncated:
            for _ in range(257):
                initial.tool("tool", "lookup", monotonic_ns(), "ok")
        clock.advance(2)
        initial.waiting()
        await early.flush()
        clock.advance(28 if bridged else 38)
        first = Observer(early, start(store, "chat", "text"), None)
        first.answered(community=True)
        clock.advance(1)
        first.replied()

        async def commit_first():
            first.restored("billing", "billing")
            first.waiting()
            await early.flush()

        if not reverse:
            await commit_first()
        clock.advance(2 if bridged else 1)
        last = later.begin(start(store, "chat", "text"), new=False)
        last.position("routing", None)
        last.answered(community=False)
        clock.advance(1)
        last.waiting()
        await later.flush()
        if reverse:
            await commit_first()
        clock.advance(30)
        await later.sweep()
        await later.flush()
        repo = RecordRepository(container=store.replica("reader"), utc_now=clock.utc_now)
        final = (await repo.load("chat")).record
        assert final.active_since == origin + timedelta(seconds=0 if bridged else 40)
        assert final.reopen_offsets_ms == (() if truncated or bridged else (40_000,))
        assert final.reopen_count == int(not bridged) and final.truncated is truncated
        assert final.length_seconds == (34 if bridged else 5)
        assert final.ended_at == origin + timedelta(seconds=34 if bridged else 43)
        assert final.current_agent_id == "routing" and final.turn_id == last.nonce
        assert final.facts.community_answer and not final.facts.last_answer
        assert final.end_reason == "idle" and final.outcome == "unresolved"
        assert not early.counts["dropped"] and not later.counts["dropped"]


@pytest.mark.anyio
@pytest.mark.parametrize("reverse", [False, True], ids=["predecessor_first", "successor_first"])
@pytest.mark.parametrize("truncated", [False, True])
@pytest.mark.parametrize("failure", [None, "lost_client"])
async def test_delayed_checkpoint_extends_only_its_predecessor_before_completion(
    reverse, truncated, failure, monkeypatch
):
    store = RecordStore()
    now = store.clock.utc_now
    origin = now()
    reader = RecordRepository(container=store.replica("reader"), utc_now=now)
    async with worker(store, "a") as a, worker(store, "b") as b:
        original = start(store, "chat", "text")
        if truncated:
            for _ in range(257):
                original = original.add_failure(FailedTurn(offsetMs=0, code="lost_client"))
        first = a.begin(original, new=True)
        await a.flush()
        pending = []
        with monkeypatch.context() as patch:
            patch.setattr(a, "enqueue", pending.append)
            store.clock.advance(20)
            first.position("billing", "billing")
            first.tool("billing-tool", "lookup", monotonic_ns(), "ok")
            a.tick()
            store.clock.advance(11)
            first.answered(community=True)
            first.waiting(failure)
        checkpoint, completion = pending
        assert checkpoint.at == origin + timedelta(seconds=20)
        assert completion.at == origin + timedelta(seconds=31)

        async def deliver():
            a.enqueue(checkpoint)
            await a.flush()
            state = (await reader.load("chat")).record
            assert state.tool_call_count == 1
            if reverse:
                assert state.current_agent_id == "routing" and not state.running
                assert state.last_checkpoint_at == origin + timedelta(seconds=31)
                assert state.last_reply_at == origin + timedelta(seconds=32)
                assert state.due_at == origin + timedelta(seconds=62)
            a.enqueue(checkpoint)  # A replay must not double-count the cumulative evidence.
            a.enqueue(completion)
            await a.flush()

        if not reverse:
            await deliver()
        second = b.begin(start(store, "chat", "text"), new=False)
        second.position("routing", None)
        second.answered(community=False)
        await b.flush()
        store.clock.advance(1)
        second.waiting()
        await b.flush()
        if reverse:
            await deliver()
        store.clock.advance(30)
        await b.sweep()
        await b.flush()
        final = (await reader.load("chat")).record
        assert final.length_seconds == 32 and final.active_since == origin
        assert final.reopen_count == 0 and not final.reopen_offsets_ms
        assert final.truncated is truncated and final.tool_call_count == 1
        assert len(final.tool_calls) == int(not truncated)
        assert final.failed_turn_count == original.failed_turn_count + int(failure is not None)
        if failure and not truncated:
            assert final.failed_turns == (FailedTurn(offsetMs=31_000, code=failure),)
        assert final.turn_id == second.nonce and final.current_agent_id == "routing"
        assert final.current_community_id is None and not final.facts.last_answer
        assert final.facts.community_answer and not final.facts.failed
        assert final.last_reply_at == final.ended_at == origin + timedelta(seconds=32)
        assert final.end_reason == "idle" and final.outcome == "unresolved"
        assert a.counts["periodic"] == 1 and a.counts["waiting"] == 1
        assert not a.counts["dropped"] and not b.counts["dropped"]


@pytest.mark.anyio
@pytest.mark.parametrize("reverse", [False, True], ids=["predecessor_first", "successor_first"])
@pytest.mark.parametrize("completed", [29, 30, 31])
@pytest.mark.parametrize("truncated", [False, True])
@pytest.mark.parametrize("failure", [None, "lost_client", "upstream_unavailable"])
async def test_delayed_completion_can_bridge_only_a_premature_restart(
    reverse, completed, truncated, failure, monkeypatch
):
    store = RecordStore()
    now = store.clock.utc_now
    origin = now()
    async with worker(store, "a") as a, worker(store, "b") as b:
        original = start(store, "chat", "text")
        if truncated:
            for _ in range(257):
                original = original.add_failure(FailedTurn(offsetMs=0, code="lost_client"))
        first = a.begin(original, new=True)
        await a.flush()
        store.clock.advance(completed)
        first.position("billing", "billing")
        first.answered(community=True)
        first.tool("billing-tool", "lookup", monotonic_ns(), "ok")
        first.delta = first.delta.add_handover(
            Handover(
                fromAgentId="billing",
                toAgentId="desk",
                communityId="billing",
                path="routing",
                result="applied",
                offsetMs=first.offset(),
            )
        )
        pending = []
        with monkeypatch.context() as patch:
            patch.setattr(a, "enqueue", pending.append)
            first.waiting(failure)
        (waiting,) = pending
        assert waiting.at == origin + timedelta(seconds=completed)

        async def deliver():
            a.enqueue(waiting)
            await a.flush()

        if not reverse:
            await deliver()
        successor = 32 if failure else 31
        store.clock.advance(successor - completed)
        second = b.begin(start(store, "chat", "text"), new=False)
        second.position("routing", None)
        second.answered(community=False)
        await b.flush()
        store.clock.advance(1)
        second.waiting()
        await b.flush()
        if reverse:
            await deliver()
        store.clock.advance(30)
        await b.sweep()
        await b.flush()
        repo = RecordRepository(container=store.replica("reader"), utc_now=now)
        final = (await repo.load("chat")).record
        timely = completed < 30
        assert final.length_seconds == (successor + 1 if timely else 1)
        assert final.active_since == origin + timedelta(seconds=0 if timely else successor)
        assert final.reopen_count == int(not timely)
        assert final.reopen_offsets_ms == (() if timely or truncated else (successor * 1000,))
        assert final.truncated is truncated
        assert final.turn_id == second.nonce and final.current_agent_id == "routing"
        assert final.current_community_id is None and not final.facts.last_answer
        assert final.facts.community_answer is timely
        assert final.last_reply_at == final.ended_at == origin + timedelta(seconds=successor + 1)
        assert final.tool_call_count == final.handover_count == int(timely)
        assert final.failed_turn_count == original.failed_turn_count + int(timely and bool(failure))
        if not truncated:
            assert len(final.tool_calls) == len(final.handovers) == int(timely)
            assert final.failed_turns == (
                (FailedTurn(offsetMs=completed * 1000, code=failure),) if timely and failure else ()
            )
        assert (first.nonce in final.recent) is timely
        assert first.discard is not timely
        assert not final.facts.failed
        assert final.end_reason == "idle"
        assert final.outcome == ("unresolved" if timely else "caller_left")
        assert a.counts["dropped"] == int(not timely) and not b.counts["dropped"]


@pytest.mark.anyio
@pytest.mark.parametrize("closed", [False, True], ids=["waiting", "idle"])
async def test_delayed_community_answer_preserves_latest_turn_and_changes_idle_outcome(closed):
    store = RecordStore()
    async with worker(store, "early") as early, worker(store, "later") as later:
        early.begin(start(store, "chat", "text"), new=True).waiting()
        await early.flush()
        store.clock.advance(1)
        first = early.begin(start(store, "chat", "text"), new=False)
        await early.flush()
        first.position("billing", "billing")
        first.answered(community=True)
        first.replied()
        entered, resume = asyncio.Event(), asyncio.Event()
        repo = await early._store()
        load = repo.load

        async def held(*args, **kwargs):
            entered.set()
            await resume.wait()
            return await load(*args, **kwargs)

        repo.load = held
        first.waiting()
        await asyncio.wait_for(entered.wait(), 1)
        store.clock.advance(1)
        last = later.begin(start(store, "chat", "text"), new=False)
        last.position("routing", None)
        last.answered(community=False)
        last.waiting()
        await later.flush()
        if closed:
            store.clock.advance(30)
            await later.sweep()
            await later.flush()
        before = store._container.records["chat"]
        if closed:
            assert before["outcome"] == "caller_left"
        resume.set()
        await early.flush()
        after = store._container.records["chat"]
        assert after["facts"] == {**before["facts"], "community_answer": True}
        for field in ("currentAgentId", "currentCommunityId", "turnId", "lastReplyAt", "dueAt"):
            assert after[field] == before[field]
        if closed:
            assert after["endedAt"] == before["endedAt"]
        else:
            store.clock.advance(30)
            await later.sweep()
            await later.flush()
        final = store._container.records["chat"]
        assert final["endReason"] == "idle" and final["outcome"] == "unresolved"
        assert not early.counts["dropped"]


@pytest.mark.anyio
@pytest.mark.parametrize("proof", ["save", "recheck", "late_save", "own_order"])
async def test_transient_primary_failure_waits_for_proof_in_the_same_dispatch(proof):
    store = RecordStore()
    attempts = []
    failed, retried = asyncio.Event(), asyncio.Event()

    async def verify():
        attempts.append(store.clock.utc_now())
        if len(attempts) == 1:
            failed.set()
            raise PermissionError("history_order_unavailable")
        retried.set()
        if proof == "late_save":
            raise PermissionError("history_order_unavailable")
        if proof == "own_order":
            return HistoryOrder(current=False, saved=turn.nonce, goodbye=turn.nonce)
        return HistoryOrder(current=True, saved=None, goodbye=None)

    async with worker(store) as writer:
        writer.begin(start(store, "chat", "text"), new=True).waiting()
        await writer.flush()
        store.clock.advance(1)
        turn = Observer(writer, start(store, "chat", "text"), None)
        turn.verified = False
        turn.verify_history = verify
        turn.restored("welcome", None)
        await asyncio.wait_for(failed.wait(), 1)
        assert not turn.discard and len(store._versions["chat"]) == 2
        if proof != "save":
            await asyncio.wait_for(retried.wait(), 1.9)
        if proof not in ("recheck", "own_order"):
            turn.history_saved()
        turn.end("goodbye")
        await asyncio.wait_for(writer.flush(), 1)
        assert len(attempts) == (1 if proof == "save" else 2)
        assert not writer.counts["dropped"] and not writer.counts["unresolved"]
        assert store._versions["chat"][-2].document["running"]
        assert store._versions["chat"][-1].document["endReason"] == "goodbye"


@pytest.mark.anyio
async def test_unverifiable_history_never_submits_an_unsafe_replace():
    store = RecordStore()
    attempts = []

    async def unavailable():
        attempts.append(asyncio.get_running_loop().time())
        raise PermissionError("history_order_unavailable")

    async with worker(store) as writer:
        writer.begin(start(store, "chat", "text"), new=True).waiting()
        await writer.flush()
        store.clock.advance(1)
        turn = Observer(writer, start(store, "chat", "text"), None)
        turn.verified = False
        turn.verify_history = unavailable
        turn.restored("welcome", None)
        turn.waiting("lost_client")
        await writer.flush()
        assert len(attempts) == 2
        assert 1.9 <= asyncio.get_running_loop().time() - attempts[0] < 2.3
        assert len(store._versions["chat"]) == 2
        assert writer.counts["unresolved"] == writer.counts["dropped"] == 1
        assert not writer.counts["late"] and not writer.counts["missing"]


@pytest.mark.anyio
@pytest.mark.parametrize("arrives", [False, True])
async def test_goodbye_needs_completion_not_running_of_unsaved_predecessor(arrives):
    store = RecordStore()
    async with worker(store, "a") as a, worker(store, "b") as b:
        a.begin(start(store, "chat", "text"), new=True).waiting()
        await a.flush()
        store.clock.advance(1)
        failed = a.begin(start(store, "chat", "text"), new=False)
        await a.flush()
        store.clock.advance(1)
        final = b.begin(start(store, "chat", "text"), new=False)
        final.predecessors = (failed.nonce,)
        await b.flush()
        final.end("goodbye")
        if arrives:
            failed.waiting("lost_client")
            await a.flush()
        await b.flush()
        versions = store._versions["chat"]
        assert b.counts["dropped"] == b.counts["unresolved"] == int(not arrives)
        if arrives:
            assert versions[-1].document["endReason"] == "goodbye"
            assert versions[-1].document["failedTurnCount"] == 1
            assert versions[-1].document["outcome"] != "error"
        else:
            assert all(v.document["status"] == "active" for v in versions)


@pytest.mark.anyio
@pytest.mark.parametrize("case", ["pending", "uncertain", "expired"])
async def test_no_backfill_and_only_positive_absence_counts_as_missing(case):
    store = RecordStore(deletion_delay=20)
    now = store.clock.utc_now
    replica = store.replica("b")
    if case == "pending":
        replica.propagation_delay = 1
    repo = RecordRepository(
        container=replica, utc_now=now, test_ttl_seconds=1 if case == "expired" else 30
    )
    record = Record.start(
        id="c",
        at=now(),
        revision=Revision(id="v", number=1),
        channel="text",
        entry_agent_id="welcome",
    )
    if case != "uncertain":
        await repo.save(record, mutation_id="a" * 32)
    if case == "expired":
        store.clock.advance(1)
    if case == "pending":
        replica = store.replica("a")
        read = replica.read_item

        async def delayed(**kwargs):
            try:
                return await read(**kwargs)
            finally:
                store.clock.advance(1)

        replica.read_item = delayed
        repo = RecordRepository(container=replica, utc_now=now)
    async with RecordWriter(repo, utc_now=now) as writer:
        writer.begin(record, new=False).waiting(failure="lost_client")
        await writer.flush()
        assert writer.counts["missing"] == int(case == "expired")
        assert writer.counts["unresolved"] == int(case == "uncertain")
        if case == "pending":
            assert (await repo.load("c")).record.failed_turn_count == 1
        else:
            assert len(store.attempts) == int(case == "expired")
