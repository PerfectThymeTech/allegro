"""Authenticated chat and asynchronous, session-consistent record transitions."""

import asyncio
from datetime import timedelta
from time import monotonic_ns

import pytest

from caller_runtime.adapters.record_repository import RecordRepository
from caller_runtime.domain.records import Handover, Record, Revision
from caller_runtime.services.conversation import ConversationExecutor
from caller_runtime.services.conversation_policy import ConversationPolicy
from caller_runtime.services.record_queries import live
from caller_runtime.services.record_writer import Observer, RecordWriter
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
from tests.record_doubles import RecordStore
from tests.unit.test_record_writer import start, worker


@pytest.fixture
def anyio_backend():
    return "asyncio"


def identifier(response):
    events = parse_sse(response.text)
    assert response.status_code == 200 and events[0][0] == "conversation"
    return events[0][1]["conversationId"]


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
            second.end("goodbye")
        else:
            second.waiting()
        await later.flush()
        newest = (await repo.load("chat")).record
        assert newest.first_community_id == "sales" and newest.truncated and not newest.handovers

        first.restored("billing", "billing")
        first.waiting()
        await early.flush()
        merged = (await repo.load("chat")).record
        assert merged.first_community_id == "billing" and not merged.handovers
        assert merged.first_community_offset_ms == (
            first_visit_at - merged.started_at
        ) // timedelta(milliseconds=1)
        assert merged.current_community_id == newest.current_community_id == "sales"
        assert [revision.id for revision in merged.revisions_used] == ["r1", "r2", "r3"]
        assert merged.tool_call_count == 257 and merged.handover_count == 2
        assert (merged.status, merged.ended_at, merged.length_seconds, merged.outcome) == (
            newest.status,
            newest.ended_at,
            newest.length_seconds,
            newest.outcome,
        )
        assert not early.counts["late"]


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
