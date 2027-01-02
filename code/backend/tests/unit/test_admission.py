"""Strict shared browser-test authority and independently verified cleanup contracts."""

import asyncio
import copy
import json
from datetime import datetime, timedelta
from unittest.mock import ANY, AsyncMock, Mock

import pytest

from tests.doubles import model_reply, model_stream


@pytest.fixture
def authority_store():
    from caller_runtime.adapters.admission_repository import TestAdmissionRepository
    from tests.doubles import ContainerDouble

    container = ContainerDouble()
    return TestAdmissionRepository(container=container), container


@pytest.fixture
def live_case(admission_case):
    from types import SimpleNamespace

    from caller_runtime.adapters.gpt_live import GptLiveAdapter
    from tests.doubles import live_closed, live_started

    service, repository, container, clock, permit, cache = admission_case

    class Socket:
        def __init__(self):
            self.events, self.sent = asyncio.Queue(), []
            self.closed = 0
            self.close_reply = True

        async def send(self, raw):
            event = json.loads(raw)
            self.sent.append(event)
            if event["type"] == "session.start":
                self.start = event
                await self.events.put(live_started(event, "sess-case-fixture"))
            elif event["type"] in {"session.input_audio.mute", "session.input_audio.unmute"}:
                await self.events.put(
                    json.dumps({"type": event["type"] + "d", "event_id": "event_mute"})
                )
            elif event["type"] == "session.close" and self.close_reply:
                await self.events.put(live_closed(self.start, "sess-case-fixture", 3))

        async def recv(self):
            return await self.events.get()

        async def close(self):
            self.closed += 1

    class Credentials:
        async def get_token(self, scope):
            return SimpleNamespace(
                token="synthetic-live-token", expires_on=clock.utc_now().timestamp() + 900
            )

    socket = Socket()

    async def connect(url, **options):
        return socket

    adapter = GptLiveAdapter(
        endpoint="https://approved-fixture.openai.azure.com",
        approved_hosts=frozenset({"approved-fixture.openai.azure.com"}),
        credential=Credentials(),
        admission=service,
        utc_now=clock.utc_now,
        voice="marin",
        socket_factory=connect,
    )

    async def opened():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1, mode="speech"))
        session = await adapter.start(slot, instructions="Synthetic voice instructions")
        await service.mark_ready(slot.session_id, slot.owner_epoch)
        return slot, session

    return service, repository, clock, socket, opened


def test_live_pcm_and_delegation_context_use_only_documented_session_events(live_case):
    import base64

    service, repository, clock, socket, opened = live_case

    async def scenario():
        slot, session = await opened()
        pcm = b"\x01\x00" * 480
        await session.send_audio(pcm)
        assert socket.sent[-1] == {
            "type": "session.input_audio.append",
            "audio": base64.b64encode(pcm).decode(),
        }
        # The GPT-Live input mute is gone: the browser stops its own capture (T047).
        assert not hasattr(session, "set_muted")
        await socket.events.put(
            json.dumps(
                {
                    "type": "session.delegation.created",
                    "offset_ms": 10,
                    "delegation": {"id": "item-case", "type": "delegation", "target": "client"},
                }
            )
        )
        event = await session.next_event()
        assert event["delegation"]["id"] == "item-case" and "task" not in event
        await session.append_context("item-case", "Synthetic reviewed facts")
        assert socket.sent[-1]["type"] == "session.commentary.append"
        assert socket.sent[-1]["delegation_id"] == "item-case"
        assert (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0].idle_expires_at == slot.idle_expires_at
        await session.close()

    asyncio.run(scenario())


def test_live_context_ack_and_invalid_input_never_mean_task_or_playback_success(live_case):
    service, repository, clock, socket, opened = live_case

    async def scenario():
        slot, session = await opened()
        before = len(socket.sent)
        with pytest.raises(PermissionError):
            await session.send_audio(b"\0")
        with pytest.raises(PermissionError):
            await session.append_context("unknown-delegation", "Synthetic facts")
        assert len(socket.sent) == before
        await socket.events.put(
            json.dumps(
                {
                    "type": "session.delegation.created",
                    "offset_ms": 10,
                    "delegation": {"id": "item-case", "type": "delegation", "target": "client"},
                }
            )
        )
        await session.next_event()
        with pytest.raises(PermissionError):
            await session.append_context("item-case", "x" * 501)
        await session.append_context("item-case", "Synthetic reviewed facts", quiet=True)
        assert socket.sent[-1]["type"] == "session.thinking.append"
        await socket.events.put(
            json.dumps({"type": "session.thinking.appended", "start_ms": 10, "end_ms": 20})
        )
        acknowledgement = await session.next_event()
        assert acknowledgement["type"] == "session.thinking.appended"
        assert not {"completed", "played", "success"}.intersection(acknowledgement)
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert observed.settled_through == 0 and observed.idle_expires_at == slot.idle_expires_at
        await session.close()

    asyncio.run(scenario())


def test_live_late_generation_audio_is_fenced_without_relabelling(live_case):
    import base64

    service, repository, clock, socket, opened = live_case

    async def scenario():
        slot, session = await opened()
        await service.mark_terminal(slot.session_id, slot.owner_epoch)
        await socket.events.put(
            json.dumps(
                {
                    "type": "session.output_audio.delta",
                    "delta": base64.b64encode(b"\0\0" * 480).decode(),
                }
            )
        )
        with pytest.raises(PermissionError):
            await session.next_event()
        assert session.intent.generation == 1
        await session.close()

    asyncio.run(scenario())


def test_speech_transition_keeps_generation_and_open_live_and_raises_the_agent_epoch(live_case):
    from caller_runtime.domain.conversation import WorkBudget
    from caller_runtime.services.admission import AdmissionError

    service, repository, clock, socket, opened = live_case

    async def scenario():
        slot, session = await opened()
        slot = await service.check_output(slot.session_id, slot.owner_epoch, generation=1)
        work = WorkBudget(clock.utc_now(), clock.utc_now() + timedelta(seconds=10))
        # The Live attempt is still open: no `live_segment_not_closed` any more (feature 007).
        moved = await service.transition(
            slot.session_id,
            slot.owner_epoch,
            source_agent_id=slot.active_agent_id,
            source_agent_epoch=slot.agent_epoch,
            target_agent_id="routing",
            target_community_id=None,
            work=work,
        )
        assert moved.generation == slot.generation
        assert moved.agent_epoch == slot.agent_epoch + 1
        assert moved.resources["live"].attempted == 1 and moved.resources["live"].settled == 0
        with pytest.raises(AdmissionError, match="stale_agent_epoch"):
            await service.transition(
                slot.session_id,
                slot.owner_epoch,
                source_agent_id="routing",
                source_agent_epoch=slot.agent_epoch,
                target_agent_id="goodbye",
                target_community_id=None,
                work=work,
            )
        # Retiring a generation is unchanged for the cases that still need it.
        retired = await service.retire_generation(
            slot.session_id, slot.owner_epoch, generation=moved.generation, work=work
        )
        assert retired.generation == moved.generation + 1
        assert retired.agent_epoch == moved.agent_epoch
        await session.close()

    asyncio.run(scenario())


def test_text_transition_still_raises_the_generation(admission_case):
    from caller_runtime.domain.conversation import WorkBudget

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        slot = await service.mark_ready(slot.session_id, slot.owner_epoch)
        moved = await service.transition(
            slot.session_id,
            slot.owner_epoch,
            source_agent_id=slot.active_agent_id,
            source_agent_epoch=slot.agent_epoch,
            target_agent_id="routing",
            target_community_id=None,
            work=WorkBudget(clock.utc_now(), clock.utc_now() + timedelta(seconds=10)),
        )
        assert (moved.generation, moved.agent_epoch) == (
            slot.generation + 1,
            slot.agent_epoch + 1,
        )

    asyncio.run(scenario())


def test_live_local_socket_disposal_without_session_closed_never_settles(live_case):
    service, repository, clock, socket, opened = live_case

    async def scenario():
        slot, session = await opened()
        socket.close_reply = False
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(session.close(), timeout=0.1)
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert socket.closed == 1 and observed.live_ever_attempted
        assert observed.closure_receipt is None and observed.settled_through == 0

    asyncio.run(scenario())


@pytest.fixture
def admission_case(authority_store, conversation_clock, runtime_revision_v2):
    from caller_runtime.domain.configuration import RevisionCache
    from caller_runtime.domain.conversation import StartPermit
    from caller_runtime.services.admission import TestAdmissionService

    repository, container = authority_store
    cache = RevisionCache(monotonic=conversation_clock.monotonic)
    cache.install(runtime_revision_v2(), etag='"admission-current"')
    service = TestAdmissionService(
        repository=repository,
        configuration=cache,
        owner_id="runtime-owner-fixture",
        utc_now=conversation_clock.utc_now,
        monotonic=conversation_clock.monotonic,
        max_clock_skew_seconds=0,
    )

    def permit(number, *, actor="manager-fixture", mode="text"):
        now = conversation_clock.utc_now()
        return StartPermit.model_validate_json(
            json.dumps(
                {
                    "iss": "https://management.example.invalid/test-permits",
                    "aud": "runtime-fixture",
                    "iat": int(now.timestamp()),
                    "exp": int(now.timestamp()) + 30,
                    "issuedAt": now.isoformat(),
                    "admissionStartedAt": now.isoformat(),
                    "admissionDeadlineUtc": (now + timedelta(seconds=10)).isoformat(),
                    "tenantId": "tenant-fixture",
                    "actorId": actor,
                    "mode": mode,
                    "managementSessionDigest": f"{number:064x}",
                    "requestId": f"request-{number}",
                    "nonce": f"{number:064x}",
                    "authExpiresAt": (now + timedelta(seconds=900)).isoformat(),
                }
            )
        )

    return service, repository, container, conversation_clock, permit, cache


async def background(*besides):
    """Let the reads that run next to the sound finish."""
    if others := asyncio.all_tasks() - {asyncio.current_task(), *besides}:
        await asyncio.wait(others)


def test_frame_rate_media_checks_share_one_authority_read_for_at_most_half_a_second(
    admission_case,
):
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    def reads():
        return sum(1 for call in container.calls if call[0] == "read")

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1, mode="speech"))
        slot = await service.mark_ready(slot.session_id, slot.owner_epoch)
        # The state of an own write serves as long as that of a read.
        clock.advance(0.5)
        before = reads()
        # About 70 checks per second hit the 20-ms store on int; one read must serve them.
        for _ in range(25):
            await service.check_media(slot.session_id, slot.owner_epoch, generation=1)
            await background()
            clock.advance(0.015625)
        assert reads() == before + 1
        clock.advance(0.25)
        await service.check_output(slot.session_id, slot.owner_epoch, generation=1)
        await background()
        assert reads() == before + 2
        # A write by this service is seen by the next media check without waiting.
        await service.mark_terminal(slot.session_id, slot.owner_epoch)
        with pytest.raises(AdmissionError, match="^terminal$"):
            await service.check_media(slot.session_id, slot.owner_epoch, generation=1)

    asyncio.run(scenario())


def test_media_checks_see_an_outside_authority_change_within_half_a_second(admission_case):
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1, mode="speech"))
        slot = await service.mark_ready(slot.session_id, slot.owner_epoch)
        await service.check_media(slot.session_id, slot.owner_epoch, generation=1)
        container.records["browser-test-authority-v1"]["slots"] = []
        clock.advance(0.5)
        # This sound starts the read and doesn't wait for it.
        await service.check_media(slot.session_id, slot.owner_epoch, generation=1)
        await background()
        with pytest.raises(AdmissionError, match="^stale_owner$"):
            await service.check_media(slot.session_id, slot.owner_epoch, generation=1)

    asyncio.run(scenario())


def test_admission_one_actor_across_cookie_and_mode_and_single_use_nonce(admission_case):
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        original_permit = permit(1)
        admitted = await service.reserve(original_permit)
        with pytest.raises(AdmissionError, match="manager_busy"):
            await service.reserve(permit(2, mode="speech"))
        with pytest.raises(AdmissionError, match="permit_replayed"):
            await service.reserve(original_permit)
        authority = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority
        assert [slot.session_id for slot in authority.slots] == [admitted.session_id]
        assert original_permit.nonce_digest in authority.consumed_nonces
        assert permit(2, mode="speech").nonce_digest in authority.consumed_nonces

    asyncio.run(scenario())


def test_five_global_slots_remain_occupied_after_lifetime_or_lease_time(
    admission_case, runtime_revision_v2
):
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        for number in range(1, 6):
            await service.reserve(permit(number, actor=f"manager-{number}"))
        clock.advance(1000)
        cache.install(runtime_revision_v2(2), etag='"new-current"')
        with pytest.raises(AdmissionError, match="capacity_unavailable"):
            await service.reserve(permit(6, actor="manager-six"))
        assert (
            len(
                (
                    await repository.read(deadline=asyncio.get_running_loop().time() + 1)
                ).authority.slots
            )
            == 5
        )

    asyncio.run(scenario())


def test_admission_never_initializes_missing_authority(admission_case):
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case
    with pytest.raises(AdmissionError, match="authority_unavailable"):
        asyncio.run(service.reserve(permit(1)))
    assert container.records == {} and all(call[0] == "read" for call in container.calls)


@pytest.mark.parametrize("operation", ["reserve", "fence_for_cleanup", "heartbeat"])
def test_admission_conflicts_are_ten_attempts_without_replacing_session(admission_case, operation):
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        if operation == "reserve":
            write = service.reserve(permit(1))
        else:
            slot = await service.reserve(permit(1))
            if operation == "fence_for_cleanup":
                recovery = recovery_service(admission_case, Mock())
                write = recovery.fence_for_cleanup(slot.session_id, slot.owner_epoch)
            else:
                clock.advance(1)
                write = service.heartbeat()

        before = copy.deepcopy(container.records)
        first_call = len(container.calls)
        container.conflict_on_replace = True
        with pytest.raises(AdmissionError, match="authority_conflict"):
            await write
        assert len([call for call in container.calls[first_call:] if call[0] == "replace"]) == 10
        assert container.records == before

    asyncio.run(scenario())


def test_five_calls_in_step_each_settle_and_release(admission_case, monkeypatch):
    from caller_runtime.domain.conversation import cleanup_kind
    from caller_runtime.services.admission import TestAdmissionService

    _service, repository, container, clock, permit, cache = admission_case
    # The changes of one copy go one after the other, so each call runs in its own copy.
    copies = [
        TestAdmissionService(
            repository=repository,
            configuration=cache,
            owner_id=f"owner-fixture-{number}",
            utc_now=clock.utc_now,
            monotonic=clock.monotonic,
            max_clock_skew_seconds=0,
            cleanup_verifier=Mock(verify=AsyncMock(return_value="verified")),
        )
        for number in range(1, 6)
    ]
    write = container.replace_item

    async def in_step(calls):
        """Hold each write until every unfinished call waits with one, so one wins per round."""
        waiting = []

        async def held_write(*args, **keywords):
            waiting.append(turn := asyncio.Event())
            await turn.wait()
            return await write(*args, **keywords)

        with monkeypatch.context() as patch:
            patch.setattr(container, "replace_item", held_write)
            tasks = [asyncio.create_task(call) for call in calls]
            while unfinished := [task for task in tasks if not task.done()]:
                if len(waiting) == len(unfinished):
                    for turn in waiting:
                        turn.set()
                    waiting.clear()
                await asyncio.sleep(0)
            return await asyncio.gather(*tasks, return_exceptions=True)

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        intents = []
        for number, service in enumerate(copies, 1):
            slot = await service.reserve(permit(number, actor=f"manager-{number}"))
            intents.append(
                await service.begin_attempt(
                    slot.session_id,
                    slot.owner_epoch,
                    kind="model",
                    binding_hash="a" * 64,
                    generation=slot.generation,
                )
            )
        settled = await in_step(
            [
                service.settle_attempt(intent, settlement_ref="settled-fixture")
                for service, intent in zip(copies, intents, strict=True)
            ]
        )
        assert [error for error in settled if isinstance(error, Exception)] == []
        ended = [
            await service.mark_terminal(slot.session_id, slot.owner_epoch)
            for service, slot in zip(copies, settled, strict=True)
        ]
        released = await in_step(
            [
                service.release(
                    slot.session_id,
                    slot.owner_epoch,
                    cleanup_for(slot, clock.utc_now(), cleanup_kind(slot)),
                )
                for service, slot in zip(copies, ended, strict=True)
            ]
        )
        assert released == [True] * 5
        assert container.records["browser-test-authority-v1"]["slots"] == []

    asyncio.run(scenario())


def test_intent_is_persisted_confirmed_and_terminal_fence_denies_further_attempts(admission_case):
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        intent = await service.begin_attempt(
            slot.session_id,
            slot.owner_epoch,
            kind="model",
            binding_hash="d" * 64,
            generation=1,
        )
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert observed.resources["model"].attempt == intent and observed.attempted_through == 1
        assert container.calls[-1][0] == "read"
        await service.mark_terminal(slot.session_id, slot.owner_epoch)
        with pytest.raises(AdmissionError):
            await service.begin_attempt(
                slot.session_id,
                slot.owner_epoch,
                kind="capability",
                binding_hash="e" * 64,
                generation=1,
            )
        assert (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0].attempted_through == 1

    asyncio.run(scenario())


def test_an_attempt_cancelled_while_it_is_recorded_is_settled(admission_case, monkeypatch):
    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        write, written, confirm = repository.replace, asyncio.Event(), asyncio.Event()
        observer = Mock()

        async def held_write(*arguments, **kwargs):
            observed = await write(*arguments, **kwargs)
            written.set()
            await confirm.wait()
            return observed

        def begin():
            return asyncio.create_task(
                service.begin_attempt(
                    slot.session_id,
                    slot.owner_epoch,
                    kind="model",
                    binding_hash="d" * 64,
                    generation=1,
                )
            )

        monkeypatch.setattr(repository, "replace", held_write)
        monkeypatch.setattr(service, "_settlement_observer", observer, raising=False)
        cancelled = begin()
        await written.wait()
        cancelled.cancel()
        following = begin()
        # One turn of the loop: the first cancellation arrives and the next attempt queues up.
        await asyncio.sleep(0)
        cancelled.cancel()
        confirm.set()
        with pytest.raises(asyncio.CancelledError):
            await cancelled
        intent = await following
        progress = (
            (await repository.read(deadline=asyncio.get_running_loop().time() + 1))
            .authority.slots[0]
            .resources["model"]
        )
        assert (intent.number, progress.attempt, progress.settled) == (2, intent, 1)
        assert progress.settlement_ref.startswith("model-unsent-")
        observer.record.assert_called_once_with(ANY, progress.settlement_ref)

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("kind", "failures"),
    [("model", []), ("capability", []), ("model", [True, False, True])],
    ids=["model", "capability", "failing-reads"],
)
def test_an_attempt_whose_own_time_ends_while_it_is_recorded_is_settled(
    admission_case, monkeypatch, kind, failures
):
    from caller_runtime.adapters.admission_repository import AuthorityUnavailable
    from caller_runtime.domain.conversation import WorkBudget

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        loop = asyncio.get_running_loop()
        await repository.initialize(now=clock.utc_now(), deadline=loop.time() + 1)
        slot = await service.reserve(permit(1))
        slot = await service.mark_ready(slot.session_id, slot.owner_epoch)
        read, write = repository.read, repository.replace
        reachable, held, waited = asyncio.Event(), [], []
        observer = Mock()

        async def slow_write(*arguments, deadline, **options):
            observed = await write(*arguments, deadline=deadline, **options)
            if not held:
                held.append(deadline)
                await asyncio.sleep(deadline - loop.time() + 0.01)
                raise AuthorityUnavailable()
            return observed

        async def slow_read(*, deadline):
            if held and loop.time() < deadline:
                # A cancel that waits for this read goes on only after a second.
                try:
                    await asyncio.wait_for(reachable.wait(), 1)
                except TimeoutError:
                    waited.append(deadline)
                # One failure before the attempt is found again, one while it is settled.
                if failures and failures.pop(0):
                    raise AuthorityUnavailable()
            return await read(deadline=deadline)

        monkeypatch.setattr(repository, "read", slow_read)
        monkeypatch.setattr(repository, "replace", slow_write)
        monkeypatch.setattr(service, "_settlement_observer", observer)
        now = clock.utc_now()
        with pytest.raises(TimeoutError):
            async with asyncio.timeout(0.1):
                await service.begin_attempt(
                    slot.session_id,
                    slot.owner_epoch,
                    kind=kind,
                    binding_hash="d" * 64,
                    generation=1,
                    work=WorkBudget(now, now + timedelta(seconds=0.2)),
                )
        assert held and not waited
        reachable.set()
        if background := asyncio.all_tasks() - {asyncio.current_task()}:
            await asyncio.wait(background)
        progress = (await read(deadline=loop.time() + 1)).authority.slots[0].resources[kind]
        assert progress.settled == progress.attempted == 1
        assert progress.settlement_ref.startswith(f"{kind}-unsent-")
        # The cleanup accepts only one reference for an attempt, however often it is tried.
        assert {call.args[1] for call in observer.record.mock_calls} == {progress.settlement_ref}

    asyncio.run(scenario())


def test_text_admission_cannot_record_a_live_allocation(admission_case):
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        with pytest.raises(AdmissionError, match="mode_mismatch"):
            await service.begin_attempt(
                slot.session_id, slot.owner_epoch, kind="live", binding_hash="e" * 64, generation=1
            )
        assert (
            not (await repository.read(deadline=asyncio.get_running_loop().time() + 1))
            .authority.slots[0]
            .live_ever_attempted
        )

    asyncio.run(scenario())


def test_two_instances_contend_same_actor_from_the_same_etag(admission_case, monkeypatch):
    from caller_runtime.services.admission import AdmissionError, TestAdmissionService

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        second = TestAdmissionService(
            repository=repository,
            configuration=cache,
            owner_id="other-owner-fixture",
            utc_now=clock.utc_now,
            monotonic=clock.monotonic,
            max_clock_skew_seconds=0,
        )
        original = container.read_item
        release, reads = asyncio.Event(), [0]

        async def raced_read(**keywords):
            observed = await original(**keywords)
            if reads[0] < 2:
                reads[0] += 1
                if reads[0] == 2:
                    release.set()
                await release.wait()
            return observed

        monkeypatch.setattr(container, "read_item", raced_read)
        outcomes = await asyncio.gather(
            service.reserve(permit(1)), second.reserve(permit(2)), return_exceptions=True
        )
        assert sum(not isinstance(outcome, BaseException) for outcome in outcomes) == 1
        denied = next(outcome for outcome in outcomes if isinstance(outcome, AdmissionError))
        assert denied.code == "manager_busy"
        assert (
            len(
                (
                    await repository.read(deadline=asyncio.get_running_loop().time() + 1)
                ).authority.slots
            )
            == 1
        )

    asyncio.run(scenario())


def test_stop_during_intent_confirmation_prevents_dispatch_without_clearing_slot(
    admission_case, monkeypatch
):
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        original = container.replace_item
        confirming, release = asyncio.Event(), asyncio.Event()
        blocked = [False]
        dispatched = []

        async def pause_confirmation(*arguments, **keywords):
            observed = await original(*arguments, **keywords)
            if observed["slots"][0]["attemptedThrough"] == 1 and not blocked[0]:
                blocked[0] = True
                confirming.set()
                await release.wait()
            return observed

        async def dispatch():
            await service.begin_attempt(
                slot.session_id, slot.owner_epoch, kind="model", binding_hash="d" * 64, generation=1
            )
            dispatched.append(True)

        monkeypatch.setattr(container, "replace_item", pause_confirmation)
        attempt = asyncio.create_task(dispatch())
        await confirming.wait()
        terminal = asyncio.create_task(service.mark_terminal(slot.session_id, slot.owner_epoch))
        await asyncio.sleep(0)
        release.set()
        with pytest.raises(AdmissionError, match="terminal"):
            await attempt
        await terminal
        assert dispatched == []
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert observed.terminal_fence and observed.attempted_through == 1

    asyncio.run(scenario())


def test_caller_activity_written_during_intent_confirmation_keeps_the_attempt(
    admission_case, monkeypatch
):
    from caller_runtime.domain.conversation import SessionLimits, WorkBudget

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1, mode="speech"))
        ready = await service.mark_ready(slot.session_id, slot.owner_epoch)
        limits = SessionLimits(
            started_at=slot.started_at,
            admission_deadline_utc=slot.admission_deadline_utc,
            auth_expires_at=slot.auth_expires_at,
        )
        limits.mark_ready(clock.utc_now())
        original = container.replace_item
        raced = []

        async def speak_before_confirmation(*arguments, **keywords):
            observed = await original(*arguments, **keywords)
            if observed["slots"][0]["attemptedThrough"] == 1 and not raced:
                # Caller transcript activity is written without the session lock (int, 17:18 UTC).
                clock.advance(2)
                activity = service.user_activity(
                    slot.session_id, slot.owner_epoch, generation=ready.generation, mode="speech"
                )
                raced.append(asyncio.create_task(activity))
                await asyncio.sleep(0)
            return observed

        monkeypatch.setattr(container, "replace_item", speak_before_confirmation)
        intent = await service.begin_attempt(
            slot.session_id,
            slot.owner_epoch,
            kind="model",
            binding_hash="d" * 64,
            generation=ready.generation,
            work=WorkBudget.accept(limits, clock.utc_now()),
        )
        await background()
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert len(raced) == 1 and raced[0].result().last_user_at == clock.utc_now()
        assert observed.resources["model"].attempt == intent
        assert observed.last_user_at == clock.utc_now()

    asyncio.run(scenario())


def test_lost_reservation_reply_confirms_only_the_same_local_operation(admission_case, monkeypatch):
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        original = container.replace_item
        failed = [False]

        async def lose_first_reply(**keywords):
            observed = await original(**keywords)
            if not failed[0]:
                failed[0] = True
                raise RuntimeError("synthetic-private-reservation-reply")
            return observed

        monkeypatch.setattr(container, "replace_item", lose_first_reply)
        assertion = permit(1)
        slot = await service.reserve(assertion)
        assert len([call for call in container.calls if call[0] == "replace"]) == 1
        assert (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0].session_id == slot.session_id
        with pytest.raises(AdmissionError, match="permit_replayed"):
            await service.reserve(assertion)

    asyncio.run(scenario())


def test_authoritative_ready_session_allows_media_and_new_work_at_sixty_seconds(admission_case):
    from caller_runtime.domain.conversation import SessionLimits, WorkBudget
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        clock.advance(4)
        ready = await service.mark_ready(slot.session_id, slot.owner_epoch)
        limits = SessionLimits(
            started_at=slot.started_at,
            admission_deadline_utc=slot.admission_deadline_utc,
            auth_expires_at=slot.auth_expires_at,
        )
        limits.mark_ready(clock.utc_now())
        clock.advance(56)
        active = await service.check_media(
            slot.session_id, slot.owner_epoch, generation=ready.generation
        )
        assert (
            active.ready_at == ready.ready_at
            and active.admission_deadline_utc == slot.admission_deadline_utc
        )
        work = WorkBudget.accept(limits, clock.utc_now())
        intent = await service.begin_attempt(
            slot.session_id,
            slot.owner_epoch,
            kind="model",
            binding_hash="d" * 64,
            generation=ready.generation,
            work=work,
        )
        assert intent.recorded_at == clock.utc_now()
        clock.advance(10)
        with pytest.raises(AdmissionError, match="work_deadline_exceeded"):
            await service.begin_attempt(
                slot.session_id,
                slot.owner_epoch,
                kind="capability",
                binding_hash="e" * 64,
                generation=ready.generation,
                work=work,
            )

    asyncio.run(scenario())


def test_initial_readiness_is_rejected_after_startup_even_when_permit_is_not_expired(
    admission_case,
):
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        clock.advance(10)
        with pytest.raises(AdmissionError, match="admission_deadline_exceeded"):
            await service.mark_ready(slot.session_id, slot.owner_epoch)
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert observed.ready_at is None

    asyncio.run(scenario())


def test_output_authority_check_is_bounded_and_terminal_generation_is_denied(
    admission_case, monkeypatch
):
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        await service.mark_ready(slot.session_id, slot.owner_epoch)
        deadlines = []
        original = repository.read

        async def measured(*, deadline):
            deadlines.append(deadline - asyncio.get_running_loop().time())
            return await original(deadline=deadline)

        monkeypatch.setattr(repository, "read", measured)
        clock.advance(0.5)
        await service.check_output(slot.session_id, slot.owner_epoch, generation=slot.generation)
        await background()
        assert deadlines and max(deadlines) <= 1
        await service.mark_terminal(slot.session_id, slot.owner_epoch)
        with pytest.raises(AdmissionError):
            await service.check_output(
                slot.session_id, slot.owner_epoch, generation=slot.generation
            )

    asyncio.run(scenario())


def test_authority_watcher_checks_without_extending_any_session_deadline(admission_case):
    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        await service.mark_ready(slot.session_id, slot.owner_epoch)
        stopped = asyncio.Event()
        reads = len(container.calls)

        async def end_after_check(observed):
            assert observed.admission_deadline_utc == slot.admission_deadline_utc
            assert (
                observed.expires_at == slot.expires_at
                and observed.idle_expires_at == slot.idle_expires_at
            )
            stopped.set()

        await service.watch(
            slot.session_id, slot.owner_epoch, stopped=stopped, observed=end_after_check
        )
        assert len(container.calls) > reads

    asyncio.run(scenario())


def test_authority_watcher_callback_cannot_block_rechecks_indefinitely(admission_case):
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        await service.mark_ready(slot.session_id, slot.owner_epoch)

        async def stalled(observed):
            await asyncio.Event().wait()

        with pytest.raises(AdmissionError, match="authority_unavailable"):
            await asyncio.wait_for(
                service.watch(
                    slot.session_id, slot.owner_epoch, stopped=asyncio.Event(), observed=stalled
                ),
                timeout=6,
            )

    asyncio.run(scenario())


def test_work_check_waits_for_a_slow_authority_read_within_the_work_budget(admission_case):
    from caller_runtime.domain.conversation import SessionLimits, WorkBudget

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        limits = SessionLimits(
            started_at=slot.started_at,
            admission_deadline_utc=slot.admission_deadline_utc,
            auth_expires_at=slot.auth_expires_at,
        )
        work = WorkBudget.accept(limits, clock.utc_now())
        read = container.read_item

        # A loaded CI runner stalled a start's readiness check past a 1-s read budget.
        async def slow_read(*arguments, **keywords):
            await asyncio.sleep(1.2)
            return await read(*arguments, **keywords)

        container.read_item = slow_read
        checked = await service.check_work(
            slot.session_id, slot.owner_epoch, generation=slot.generation, work=work
        )
        assert checked.session_id == slot.session_id

    asyncio.run(scenario())


@pytest.mark.parametrize(("ahead", "remaining"), [(0.5, 10), (0, 10), (-2, 8)])
def test_the_admission_deadline_is_never_later_than_ten_seconds_after_the_start(
    admission_case, monkeypatch, ahead, remaining
):
    service, repository, _, clock, permit, _ = admission_case
    monkeypatch.setattr(service, "_skew", 1)

    async def scenario():
        clock.seconds = 5 + ahead
        signed = permit(1)
        clock.seconds = 5
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(signed)
        assert slot.admission_deadline_utc - slot.started_at == timedelta(seconds=remaining)

    asyncio.run(scenario())


@pytest.mark.parametrize("source", ["_utc_now", "_monotonic"])
def test_admission_refuses_a_clock_that_goes_back(admission_case, monkeypatch, source):
    from caller_runtime.services.admission import AdmissionError

    service, repository, _, clock, permit, _ = admission_case

    async def scenario():
        clock.seconds = 5
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        await service.reserve(permit(1))
        earlier = {"_utc_now": clock.utc_now() - timedelta(seconds=1.5), "_monotonic": 4.75}
        monkeypatch.setattr(service, source, lambda: earlier[source])
        with pytest.raises(AdmissionError, match="clock_unavailable"):
            await service.reserve(permit(2, actor="second-manager"))

    asyncio.run(scenario())


def test_ten_second_budget_survives_float_rounding_on_a_coarse_clock(admission_case, monkeypatch):
    from caller_runtime.domain.conversation import SessionLimits, WorkBudget

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        limits = SessionLimits(
            started_at=slot.started_at,
            admission_deadline_utc=slot.admission_deadline_utc,
            auth_expires_at=slot.auth_expires_at,
        )
        work = WorkBudget.accept(limits, clock.utc_now())
        # Windows ticks every 15.6 ms; (60.001 + 10) - 60.001 rounds to just over 10 s.
        frozen = 60.001
        assert (frozen + 10.0) - frozen > 10
        monkeypatch.setattr(asyncio.get_running_loop(), "time", lambda: frozen)
        checked = await service.check_work(
            slot.session_id, slot.owner_epoch, generation=slot.generation, work=work
        )
        assert checked.session_id == slot.session_id

    asyncio.run(scenario())


def test_authority_watcher_tolerates_a_slow_identity_check_within_its_second(admission_case):
    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        await service.mark_ready(slot.session_id, slot.owner_epoch)
        stopped, checks = asyncio.Event(), []

        # On int a signing-key refresh inside this check ended a live session after 0.1 s.
        async def slow_identity(observed):
            await asyncio.sleep(0.3)
            checks.append(observed.session_id)
            if len(checks) == 2:
                stopped.set()

        await asyncio.wait_for(
            service.watch(
                slot.session_id, slot.owner_epoch, stopped=stopped, observed=slow_identity
            ),
            timeout=3,
        )
        assert checks == [slot.session_id, slot.session_id]

    asyncio.run(scenario())


def test_confirmed_intent_fenced_before_actual_dispatch_never_invokes_operation(admission_case):
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        intent = await service.begin_attempt(
            slot.session_id, slot.owner_epoch, kind="model", binding_hash="d" * 64, generation=1
        )
        await service.mark_terminal(slot.session_id, slot.owner_epoch)
        effects = []

        async def external():
            effects.append(True)
            return "synthetic result"

        with pytest.raises(AdmissionError):
            await service.perform(intent, external)
        assert effects == []

    asyncio.run(scenario())


def test_cancelled_external_operation_never_becomes_settled_or_replayed(admission_case):
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        intent = await service.begin_attempt(
            slot.session_id, slot.owner_epoch, kind="model", binding_hash="d" * 64, generation=1
        )
        entered = asyncio.Event()
        effects = []

        async def external():
            effects.append(True)
            entered.set()
            await asyncio.Event().wait()

        request = asyncio.create_task(service.perform(intent, external))
        await asyncio.wait_for(entered.wait(), timeout=0.5)
        request.cancel()
        with pytest.raises(asyncio.CancelledError):
            await request
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert (
            effects == [True] and observed.attempted_through == 1 and observed.settled_through == 0
        )
        with pytest.raises(AdmissionError, match="attempt_already_dispatched"):
            await service.perform(intent, external)
        assert effects == [True]

    asyncio.run(scenario())


def test_only_accepted_mode_matched_user_activity_refreshes_idle(admission_case):
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        await service.mark_ready(slot.session_id, slot.owner_epoch)
        clock.advance(60)
        unchanged = await service.check_media(slot.session_id, slot.owner_epoch, generation=1)
        assert unchanged.idle_expires_at == slot.idle_expires_at
        with pytest.raises(AdmissionError, match="mode_mismatch"):
            await service.user_activity(
                slot.session_id, slot.owner_epoch, generation=1, mode="speech"
            )
        updated = await service.user_activity(
            slot.session_id, slot.owner_epoch, generation=1, mode="text"
        )
        assert updated.last_user_at == clock.utc_now()
        assert updated.idle_expires_at == clock.utc_now() + timedelta(seconds=120)
        assert (
            updated.expires_at == slot.expires_at
            and updated.admission_deadline_utc == slot.admission_deadline_utc
        )
        clock.advance(120)
        with pytest.raises(AdmissionError):
            await service.user_activity(
                slot.session_id, slot.owner_epoch, generation=1, mode="text"
            )

    asyncio.run(scenario())


def test_admitting_revision_idle_timeout_holds_for_the_session(admission_case, runtime_revision_v2):
    from tests.unit.test_configuration_cache import schema_two_one

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        cache.install(
            schema_two_one(runtime_revision_v2(2), idleTimeoutSeconds=45), etag='"idle-45"'
        )
        slot = await service.reserve(permit(1))
        assert slot.idle_seconds == 45
        assert slot.idle_expires_at == slot.started_at + timedelta(seconds=45)
        await service.mark_ready(slot.session_id, slot.owner_epoch)
        clock.advance(30)
        # A later publication changes nothing for the running session.
        cache.install(
            schema_two_one(runtime_revision_v2(3), idleTimeoutSeconds=120), etag='"idle-120"'
        )
        updated = await service.user_activity(
            slot.session_id, slot.owner_epoch, generation=1, mode="text"
        )
        assert updated.idle_expires_at == clock.utc_now() + timedelta(seconds=45)
        other = await service.reserve(permit(2, actor="manager-two"))
        assert other.idle_seconds == 120

    asyncio.run(scenario())


def test_absent_idle_timeout_means_one_hundred_twenty_seconds(admission_case):
    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        assert slot.idle_seconds == 120

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "endpoint",
    [
        "https://api.openai.com",
        "http://approved-fixture.openai.azure.com",
        "https://approved-fixture.openai.azure.com/override",
    ],
)
def test_foundry_text_binding_rejects_public_or_noncanonical_provider_before_credentials(
    admission_case, endpoint
):
    from caller_runtime.adapters.foundry_text import FoundryTextAdapter

    service, repository, container, clock, permit, cache = admission_case

    class Credentials:
        calls = 0

        async def get_token(self, scope):
            self.calls += 1
            raise AssertionError("binding_validation_requested_credentials")

    credentials = Credentials()
    with pytest.raises(ValueError, match="invalid_foundry_text_binding"):
        FoundryTextAdapter(
            endpoint=endpoint,
            deployment="reasoning-fixture",
            approved_hosts=frozenset({"approved-fixture.openai.azure.com", "api.openai.com"}),
            credential=credentials,
            admission=service,
            utc_now=clock.utc_now,
            max_input_tokens=16384,
            max_output_tokens=512,
        )
    assert credentials.calls == 0


def test_foundry_text_uses_explicit_chat_model_and_confirmed_intent_before_http(admission_case):
    from types import SimpleNamespace

    import httpx2
    from agents import ModelSettings
    from agents.models.interface import ModelTracing
    from agents.retry import ModelRetrySettings

    from caller_runtime.adapters.foundry_text import FoundryTextAdapter
    from caller_runtime.domain.conversation import SessionLimits, WorkBudget

    service, repository, container, clock, permit, cache = admission_case
    requests, scopes = [], []

    class Credentials:
        async def get_token(self, scope):
            scopes.append(scope)
            return SimpleNamespace(
                token="synthetic-foundry-token", expires_on=clock.utc_now().timestamp() + 900
            )

    async def response(request):
        requests.append(request)
        body = json.loads(request.content)
        authority = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority
        assert authority.slots[0].resources["model"].attempt is not None
        # Reasoning deployments accept function tools only on the Responses API.
        assert request.url == "https://approved-fixture.openai.azure.com/openai/v1/responses"
        assert request.headers["authorization"] == "Bearer synthetic-foundry-token"
        assert body["model"] == "reasoning-fixture" and body["store"] is False
        assert body.get("parallel_tool_calls") in {False, None}
        assert body["max_output_tokens"] == 512 and "max_tokens" not in body
        return httpx2.Response(200, json=model_reply("Synthetic shared reply"))

    adapter = FoundryTextAdapter(
        endpoint="https://approved-fixture.openai.azure.com",
        deployment="reasoning-fixture",
        approved_hosts=frozenset({"approved-fixture.openai.azure.com"}),
        credential=Credentials(),
        admission=service,
        utc_now=clock.utc_now,
        transport=httpx2.MockTransport(response),
        max_input_tokens=16384,
        max_output_tokens=512,
    )
    assert scopes == requests == []

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        await service.mark_ready(slot.session_id, slot.owner_epoch)
        limits = SessionLimits(
            started_at=slot.started_at,
            admission_deadline_utc=slot.admission_deadline_utc,
            auth_expires_at=slot.auth_expires_at,
        )
        limits.mark_ready(clock.utc_now())
        model = adapter.model_for(slot, WorkBudget.accept(limits, clock.utc_now()))
        try:
            result = await model.get_response(
                system_instructions="Synthetic configured instructions",
                input="Synthetic accepted question",
                model_settings=ModelSettings(retry=ModelRetrySettings(max_retries=0)),
                tools=[],
                output_schema=None,
                handoffs=[],
                tracing=ModelTracing.DISABLED,
            )
            message = next(output for output in result.output if output.type == "message")
            assert message.content[0].text == "Synthetic shared reply"
            assert scopes == ["https://ai.azure.com/.default"] and len(requests) == 1
            observed = (
                await repository.read(deadline=asyncio.get_running_loop().time() + 1)
            ).authority.slots[0]
            assert observed.attempted_through == observed.settled_through == 1
            await service.mark_terminal(slot.session_id, slot.owner_epoch)
            with pytest.raises(PermissionError):
                await model.get_response(
                    system_instructions="Synthetic configured instructions",
                    input="Synthetic late question",
                    model_settings=ModelSettings(),
                    tools=[],
                    output_schema=None,
                    handoffs=[],
                    tracing=ModelTracing.DISABLED,
                )
            assert len(requests) == 1
        finally:
            await adapter.close()

    asyncio.run(scenario())


def test_foundry_text_does_not_retry_or_follow_redirect_after_recorded_attempt(admission_case):
    from types import SimpleNamespace

    import httpx2
    from agents import ModelSettings
    from agents.models.interface import ModelTracing

    from caller_runtime.adapters.foundry_text import FoundryTextAdapter
    from caller_runtime.domain.conversation import SessionLimits, WorkBudget

    service, repository, container, clock, permit, cache = admission_case
    requests = []

    class Credentials:
        async def get_token(self, scope):
            return SimpleNamespace(
                token="synthetic-foundry-token", expires_on=clock.utc_now().timestamp() + 900
            )

    async def redirect(request):
        requests.append(request)
        return httpx2.Response(
            307, headers={"Location": "https://unapproved.example.invalid/secret"}
        )

    adapter = FoundryTextAdapter(
        endpoint="https://approved-fixture.openai.azure.com",
        deployment="reasoning-fixture",
        approved_hosts=frozenset({"approved-fixture.openai.azure.com"}),
        credential=Credentials(),
        admission=service,
        utc_now=clock.utc_now,
        transport=httpx2.MockTransport(redirect),
        max_input_tokens=16384,
        max_output_tokens=512,
    )

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        await service.mark_ready(slot.session_id, slot.owner_epoch)
        limits = SessionLimits(
            started_at=slot.started_at,
            admission_deadline_utc=slot.admission_deadline_utc,
            auth_expires_at=slot.auth_expires_at,
        )
        limits.mark_ready(clock.utc_now())
        model = adapter.model_for(slot, WorkBudget.accept(limits, clock.utc_now()))
        try:
            with pytest.raises(PermissionError, match="model_unavailable") as failure:
                await model.get_response(
                    system_instructions="Synthetic instructions",
                    input="Synthetic accepted question",
                    model_settings=ModelSettings(),
                    tools=[],
                    output_schema=None,
                    handoffs=[],
                    tracing=ModelTracing.DISABLED,
                )
            assert "unapproved" not in str(failure.value)
            assert len(requests) == 1
        finally:
            await adapter.close()

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("status", "settled"), [(400, True), (429, True), (500, False), (504, False)]
)
@pytest.mark.parametrize("stream", [False, True])
def test_foundry_text_settles_only_a_definite_provider_refusal(
    admission_case, status, settled, stream
):
    from types import SimpleNamespace

    import httpx2
    from agents import ModelSettings
    from agents.models.interface import ModelTracing

    from caller_runtime.adapters.foundry_text import FoundryTextAdapter
    from caller_runtime.domain.conversation import SessionLimits, WorkBudget

    service, repository, container, clock, permit, cache = admission_case
    requests = []

    class Credentials:
        async def get_token(self, scope):
            return SimpleNamespace(
                token="synthetic-foundry-token", expires_on=clock.utc_now().timestamp() + 900
            )

    async def refuse(request):
        requests.append(request)
        return httpx2.Response(
            status,
            json={"error": {"code": "unsupported_parameter", "type": "invalid_request_error"}},
        )

    adapter = FoundryTextAdapter(
        endpoint="https://approved-fixture.openai.azure.com",
        deployment="reasoning-fixture",
        approved_hosts=frozenset({"approved-fixture.openai.azure.com"}),
        credential=Credentials(),
        admission=service,
        utc_now=clock.utc_now,
        transport=httpx2.MockTransport(refuse),
        max_input_tokens=16384,
        max_output_tokens=512,
    )

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        await service.mark_ready(slot.session_id, slot.owner_epoch)
        limits = SessionLimits(
            started_at=slot.started_at,
            admission_deadline_utc=slot.admission_deadline_utc,
            auth_expires_at=slot.auth_expires_at,
        )
        limits.mark_ready(clock.utc_now())
        model = adapter.model_for(slot, WorkBudget.accept(limits, clock.utc_now()))
        arguments = dict(
            system_instructions="Synthetic instructions",
            input="Synthetic accepted question",
            model_settings=ModelSettings(),
            tools=[],
            output_schema=None,
            handoffs=[],
            tracing=ModelTracing.DISABLED,
        )
        try:
            with pytest.raises(PermissionError, match="model_unavailable"):
                if stream:
                    async for _event in model.stream_response(**arguments):
                        pass
                else:
                    await model.get_response(**arguments)
            assert len(requests) == 1
            observed = (
                await repository.read(deadline=asyncio.get_running_loop().time() + 1)
            ).authority.slots[0]
            assert observed.attempted_through == 1
            assert observed.settled_through == (1 if settled else 0)
        finally:
            await adapter.close()

    asyncio.run(scenario())


@pytest.mark.parametrize("complete", [True, False])
def test_foundry_text_stream_is_gated_and_early_close_settles_only_after_provider_finishes(
    admission_case, complete
):
    from types import SimpleNamespace

    import httpx2
    from agents import ModelSettings
    from agents.models.interface import ModelTracing

    from caller_runtime.adapters.foundry_text import FoundryTextAdapter
    from caller_runtime.domain.conversation import SessionLimits, WorkBudget

    service, repository, container, clock, permit, cache = admission_case
    requests = []

    class Credentials:
        async def get_token(self, scope):
            return SimpleNamespace(
                token="synthetic-foundry-token", expires_on=clock.utc_now().timestamp() + 900
            )

    class Chunks(httpx2.AsyncByteStream):
        async def __aiter__(self):
            for chunk in model_stream("Synthetic streamed reply"):
                yield chunk

    async def stream(request):
        requests.append(request)
        body = json.loads(request.content)
        assert body["stream"] is True and body["store"] is False
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert observed.attempted_through == 1 and observed.settled_through == 0
        return httpx2.Response(200, headers={"Content-Type": "text/event-stream"}, stream=Chunks())

    adapter = FoundryTextAdapter(
        endpoint="https://approved-fixture.openai.azure.com",
        deployment="reasoning-fixture",
        approved_hosts=frozenset({"approved-fixture.openai.azure.com"}),
        credential=Credentials(),
        admission=service,
        utc_now=clock.utc_now,
        transport=httpx2.MockTransport(stream),
        max_input_tokens=16384,
        max_output_tokens=512,
    )

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        await service.mark_ready(slot.session_id, slot.owner_epoch)
        limits = SessionLimits(
            started_at=slot.started_at,
            admission_deadline_utc=slot.admission_deadline_utc,
            auth_expires_at=slot.auth_expires_at,
        )
        limits.mark_ready(clock.utc_now())
        iterator = adapter.model_for(
            slot, WorkBudget.accept(limits, clock.utc_now())
        ).stream_response(
            system_instructions="Synthetic configured instructions",
            input="Synthetic accepted question",
            model_settings=ModelSettings(),
            tools=[],
            output_schema=None,
            handoffs=[],
            tracing=ModelTracing.DISABLED,
        )
        try:
            if complete:
                events = [event async for event in iterator]
                assert any(event.type == "response.completed" for event in events)
                assert (
                    "".join(
                        event.delta
                        for event in events
                        if event.type == "response.output_text.delta"
                    )
                    == "Synthetic streamed reply"
                )
            else:
                await anext(iterator)
                await iterator.aclose()
                # Closing early detaches the request; it settles only once the provider finishes.
                await asyncio.wait_for(adapter.drained(), 5)
            observed = (
                await repository.read(deadline=asyncio.get_running_loop().time() + 1)
            ).authority.slots[0]
            assert observed.attempted_through == observed.settled_through == 1
            assert len(requests) == 1 and all(
                str(request.url).endswith("/openai/v1/responses") for request in requests
            )
        finally:
            await adapter.close()

    asyncio.run(scenario())


@pytest.mark.parametrize("outcome", ["late", "cap"])
@pytest.mark.parametrize("stream", [False, True])
def test_foundry_text_slow_request_finishes_in_background_and_settles_once(
    admission_case, stream, outcome
):
    from types import SimpleNamespace

    import httpx2
    from agents import ModelSettings
    from agents.models.interface import ModelTracing

    from caller_runtime.adapters.foundry_text import FoundryTextAdapter
    from caller_runtime.domain.conversation import WorkBudget

    service, repository, container, clock, permit, cache = admission_case
    requests = []
    release = asyncio.Event()

    class Credentials:
        async def get_token(self, scope):
            return SimpleNamespace(
                token="synthetic-foundry-token", expires_on=clock.utc_now().timestamp() + 900
            )

    class Chunks(httpx2.AsyncByteStream):
        async def __aiter__(self):
            for chunk in model_stream("Synthetic late reply"):
                yield chunk

    async def slow(request):
        requests.append(request)
        await release.wait()
        if stream:
            return httpx2.Response(
                200, headers={"Content-Type": "text/event-stream"}, stream=Chunks()
            )
        return httpx2.Response(200, json=model_reply("Synthetic late reply"))

    adapter = FoundryTextAdapter(
        endpoint="https://approved-fixture.openai.azure.com",
        deployment="reasoning-fixture",
        approved_hosts=frozenset({"approved-fixture.openai.azure.com"}),
        credential=Credentials(),
        admission=service,
        utc_now=clock.utc_now,
        transport=httpx2.MockTransport(slow),
        max_input_tokens=16384,
        max_output_tokens=512,
        request_cap_seconds=1.5 if outcome == "cap" else 30,
    )

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        slot = await service.mark_ready(slot.session_id, slot.owner_epoch)
        work = WorkBudget(clock.utc_now(), clock.utc_now() + timedelta(milliseconds=300))
        model = adapter.model_for(slot, work)
        arguments = dict(
            system_instructions="Synthetic instructions",
            input="Synthetic accepted question",
            model_settings=ModelSettings(),
            tools=[],
            output_schema=None,
            handoffs=[],
            tracing=ModelTracing.DISABLED,
        )
        try:
            with pytest.raises(PermissionError, match="^work_deadline_exceeded$"):
                if stream:
                    async for _event in model.stream_response(**arguments):
                        pass
                else:
                    await model.get_response(**arguments)
            # The caller stopped waiting; the request still runs and nothing is settled yet.
            assert adapter.draining
            pending = (
                await repository.read(deadline=asyncio.get_running_loop().time() + 1)
            ).authority.slots[0]
            assert pending.attempted_through == 1 and pending.settled_through == 0
            await adapter.close()
            assert not adapter.disposed
            if outcome == "late":
                release.set()
            await asyncio.wait_for(adapter.drained(), 5)
            observed = (
                await repository.read(deadline=asyncio.get_running_loop().time() + 1)
            ).authority.slots[0]
            assert observed.attempted_through == observed.settled_through == 1
            reference = observed.resources["model"].settlement_ref
            assert reference.startswith("model-abandoned-") is (outcome == "cap")
            assert len(requests) == 1 and adapter.disposed
        finally:
            release.set()
            await adapter.close()

    asyncio.run(scenario())


@pytest.mark.parametrize("failure", ["connect", "http_503"])
@pytest.mark.parametrize("stream", [False, True])
def test_foundry_text_failed_request_counts_until_the_cap_then_settles(
    admission_case, stream, failure
):
    from types import SimpleNamespace

    import httpx2
    from agents import ModelSettings
    from agents.models.interface import ModelTracing

    from caller_runtime.adapters.foundry_text import FoundryTextAdapter
    from caller_runtime.domain.conversation import WorkBudget
    from caller_runtime.observability import Telemetry

    service, repository, container, clock, permit, cache = admission_case
    telemetry = Telemetry("caller-runtime", "local")

    class Credentials:
        async def get_token(self, scope):
            return SimpleNamespace(
                token="synthetic-foundry-token", expires_on=clock.utc_now().timestamp() + 900
            )

    async def failing(request):
        if failure == "connect":
            raise httpx2.ConnectError("synthetic-private connect detail", request=request)
        return httpx2.Response(503, json={"error": {"message": "synthetic-private detail"}})

    adapter = FoundryTextAdapter(
        endpoint="https://approved-fixture.openai.azure.com",
        deployment="reasoning-fixture",
        approved_hosts=frozenset({"approved-fixture.openai.azure.com"}),
        credential=Credentials(),
        admission=service,
        utc_now=clock.utc_now,
        transport=httpx2.MockTransport(failing),
        max_input_tokens=16384,
        max_output_tokens=512,
        request_cap_seconds=1.0,
        telemetry=telemetry,
    )

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        slot = await service.mark_ready(slot.session_id, slot.owner_epoch)
        work = WorkBudget(clock.utc_now(), clock.utc_now() + timedelta(seconds=10))
        model = adapter.model_for(slot, work)
        arguments = dict(
            system_instructions="Synthetic instructions",
            input="Synthetic accepted question",
            model_settings=ModelSettings(),
            tools=[],
            output_schema=None,
            handoffs=[],
            tracing=ModelTracing.DISABLED,
        )
        try:
            with pytest.raises(PermissionError, match="^model_unavailable$"):
                if stream:
                    async for _event in model.stream_response(**arguments):
                        pass
                else:
                    await model.get_response(**arguments)
            # The provider may still be working on it, so the attempt counts until the cap.
            assert adapter.draining
            pending = (
                await repository.read(deadline=asyncio.get_running_loop().time() + 1)
            ).authority.slots[0]
            assert pending.attempted_through == 1 and pending.settled_through == 0
            await asyncio.wait_for(adapter.drained(), 5)
            observed = (
                await repository.read(deadline=asyncio.get_running_loop().time() + 1)
            ).authority.slots[0]
            assert observed.attempted_through == observed.settled_through == 1
            assert observed.resources["model"].settlement_ref.startswith("model-abandoned-")
            failures = [e for e in telemetry.events if e["event"] == "test.model.failure"]
            expected = (
                ("APIConnectionError", "request")
                if failure == "connect"
                else ("InternalServerError", "http_503")
            )
            assert [(e["error_class"], e["error_code"]) for e in failures] == [expected]
            assert "synthetic-private" not in json.dumps(telemetry.events)
        finally:
            await adapter.close()
            telemetry.close()

    asyncio.run(scenario())


def test_foundry_text_attempt_that_was_never_dispatched_is_settled_at_once(
    admission_case, monkeypatch
):
    from types import SimpleNamespace

    import httpx2
    from agents import ModelSettings
    from agents.models.interface import ModelTracing

    from caller_runtime.adapters.foundry_text import FoundryTextAdapter
    from caller_runtime.domain.conversation import WorkBudget
    from caller_runtime.observability import Telemetry

    service, repository, container, clock, permit, cache = admission_case
    telemetry = Telemetry("caller-runtime", "local")
    requests = []

    class Credentials:
        async def get_token(self, scope):
            return SimpleNamespace(
                token="synthetic-foundry-token", expires_on=clock.utc_now().timestamp() + 900
            )

    async def unexpected(request):
        requests.append(request)
        return httpx2.Response(200, json=model_reply("Unused"))

    async def broken(intent, operation, *, work=None):
        raise RuntimeError("synthetic store failure")

    monkeypatch.setattr(service, "perform", broken)
    adapter = FoundryTextAdapter(
        endpoint="https://approved-fixture.openai.azure.com",
        deployment="reasoning-fixture",
        approved_hosts=frozenset({"approved-fixture.openai.azure.com"}),
        credential=Credentials(),
        admission=service,
        utc_now=clock.utc_now,
        transport=httpx2.MockTransport(unexpected),
        max_input_tokens=16384,
        max_output_tokens=512,
        telemetry=telemetry,
    )

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        slot = await service.mark_ready(slot.session_id, slot.owner_epoch)
        work = WorkBudget(clock.utc_now(), clock.utc_now() + timedelta(seconds=10))
        try:
            with pytest.raises(PermissionError, match="^model_unavailable$"):
                await adapter.model_for(slot, work).get_response(
                    system_instructions="Synthetic instructions",
                    input="Synthetic accepted question",
                    model_settings=ModelSettings(),
                    tools=[],
                    output_schema=None,
                    handoffs=[],
                    tracing=ModelTracing.DISABLED,
                )
            assert not adapter.draining and not requests
            observed = (
                await repository.read(deadline=asyncio.get_running_loop().time() + 1)
            ).authority.slots[0]
            assert observed.attempted_through == observed.settled_through == 1
            assert observed.resources["model"].settlement_ref.startswith("model-unsent-")
            failures = [e for e in telemetry.events if e["event"] == "test.model.failure"]
            assert [(e["error_class"], e["error_code"]) for e in failures] == [
                ("RuntimeError", "admission")
            ]
        finally:
            await adapter.close()
            telemetry.close()

    asyncio.run(scenario())


def test_foundry_text_caps_transport_body_before_sdk_json_parse(admission_case):
    from types import SimpleNamespace

    import httpx2
    from agents import ModelSettings
    from agents.models.interface import ModelTracing

    from caller_runtime.adapters.foundry_text import FoundryTextAdapter
    from caller_runtime.domain.conversation import SessionLimits, WorkBudget

    service, repository, container, clock, permit, cache = admission_case
    chunks = []

    class Credentials:
        async def get_token(self, scope):
            return SimpleNamespace(
                token="synthetic-foundry-token", expires_on=clock.utc_now().timestamp() + 900
            )

    class Huge(httpx2.AsyncByteStream):
        async def __aiter__(self):
            for index in range(12):
                chunks.append(index)
                yield b" " * (64 * 1024)

    async def oversized(request):
        return httpx2.Response(200, headers={"Content-Type": "application/json"}, stream=Huge())

    adapter = FoundryTextAdapter(
        endpoint="https://approved-fixture.openai.azure.com",
        deployment="reasoning-fixture",
        approved_hosts=frozenset({"approved-fixture.openai.azure.com"}),
        credential=Credentials(),
        admission=service,
        utc_now=clock.utc_now,
        transport=httpx2.MockTransport(oversized),
        max_input_tokens=16384,
        max_output_tokens=512,
    )

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        await service.mark_ready(slot.session_id, slot.owner_epoch)
        limits = SessionLimits(
            started_at=slot.started_at,
            admission_deadline_utc=slot.admission_deadline_utc,
            auth_expires_at=slot.auth_expires_at,
        )
        limits.mark_ready(clock.utc_now())
        try:
            with pytest.raises(PermissionError, match="model_unavailable"):
                await adapter.model_for(
                    slot, WorkBudget.accept(limits, clock.utc_now())
                ).get_response(
                    system_instructions="Synthetic instructions",
                    input="Synthetic accepted question",
                    model_settings=ModelSettings(),
                    tools=[],
                    output_schema=None,
                    handoffs=[],
                    tracing=ModelTracing.DISABLED,
                )
            assert len(chunks) <= 5, "Provider response was buffered before applying its byte limit"
            observed = (
                await repository.read(deadline=asyncio.get_running_loop().time() + 1)
            ).authority.slots[0]
            assert observed.attempted_through == 1 and observed.settled_through == 0
        finally:
            await adapter.close()

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "override",
    [
        {"extra_body": {"store": True}},
        {"extra_headers": {"Authorization": "synthetic-forbidden-override"}},
    ],
)
def test_foundry_text_request_overrides_reject_before_credentials_or_model_intent(
    admission_case, override
):
    from agents import ModelSettings
    from agents.models.interface import ModelTracing

    from caller_runtime.adapters.foundry_text import FoundryTextAdapter
    from caller_runtime.domain.conversation import SessionLimits, WorkBudget

    service, repository, container, clock, permit, cache = admission_case

    class Credentials:
        calls = 0

        async def get_token(self, scope):
            self.calls += 1
            raise AssertionError("unsafe_request_acquired_credentials")

    credentials = Credentials()
    adapter = FoundryTextAdapter(
        endpoint="https://approved-fixture.openai.azure.com",
        deployment="reasoning-fixture",
        approved_hosts=frozenset({"approved-fixture.openai.azure.com"}),
        credential=credentials,
        admission=service,
        utc_now=clock.utc_now,
        max_input_tokens=16384,
        max_output_tokens=512,
    )

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        await service.mark_ready(slot.session_id, slot.owner_epoch)
        limits = SessionLimits(
            started_at=slot.started_at,
            admission_deadline_utc=slot.admission_deadline_utc,
            auth_expires_at=slot.auth_expires_at,
        )
        limits.mark_ready(clock.utc_now())
        try:
            with pytest.raises(PermissionError, match="unapproved_model_request"):
                await adapter.model_for(
                    slot, WorkBudget.accept(limits, clock.utc_now())
                ).get_response(
                    system_instructions="Synthetic instructions",
                    input="Synthetic accepted question",
                    model_settings=ModelSettings(**override),
                    tools=[],
                    output_schema=None,
                    handoffs=[],
                    tracing=ModelTracing.DISABLED,
                )
            assert credentials.calls == 0
            assert (
                await repository.read(deadline=asyncio.get_running_loop().time() + 1)
            ).authority.slots[0].attempted_through == 0
        finally:
            await adapter.close()

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "endpoint",
    [
        "https://api.openai.com",
        "http://approved-fixture.openai.azure.com",
        "https://approved-fixture.openai.azure.com/override",
    ],
)
def test_gpt_live_binding_is_explicit_azure_only_and_credential_lazy(admission_case, endpoint):
    from caller_runtime.adapters.gpt_live import GptLiveAdapter

    service, repository, container, clock, permit, cache = admission_case

    class Credentials:
        calls = 0

        async def get_token(self, scope):
            self.calls += 1
            raise AssertionError("invalid_live_binding_requested_credentials")

    credential = Credentials()
    with pytest.raises(ValueError, match="invalid_live_binding"):
        GptLiveAdapter(
            endpoint=endpoint,
            approved_hosts=frozenset({"api.openai.com", "approved-fixture.openai.azure.com"}),
            credential=credential,
            admission=service,
            utc_now=clock.utc_now,
            voice="marin",
        )
    assert credential.calls == 0


def test_gpt_live_connection_confirms_intent_and_exact_started_binding_before_audio(admission_case):
    from types import SimpleNamespace

    from caller_runtime.adapters.gpt_live import GptLiveAdapter
    from tests.doubles import live_closed, live_started

    service, repository, container, clock, permit, cache = admission_case
    scopes, connects, messages = [], [], []

    class Credentials:
        async def get_token(self, scope):
            scopes.append(scope)
            return SimpleNamespace(
                token="synthetic-live-token", expires_on=clock.utc_now().timestamp() + 900
            )

    class Socket:
        closed = 0

        def __init__(self):
            self.events = asyncio.Queue()

        async def send(self, raw):
            event = json.loads(raw)
            messages.append(event)
            if event["type"] == "session.start":
                self.start = event
                await self.events.put(live_started(event, "sess-live-fixture"))
            elif event["type"] == "session.close":
                await self.events.put(live_closed(self.start, "sess-live-fixture", 3))

        async def recv(self):
            return await self.events.get()

        async def close(self):
            self.closed += 1

    socket = Socket()

    async def connect(url, **options):
        connects.append((url, options))
        authority = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority
        assert authority.slots[0].live_ever_attempted
        assert authority.slots[0].resources["live"].attempt is not None
        assert url == "https://approved-fixture.openai.azure.com/openai/v1"
        assert options["token"] == "synthetic-live-token"
        assert options["max_size"] == 256 * 1024 and options["max_queue"] == 1
        # Reads pause while playback credit is exhausted, so the pong deadline outlasts that wait.
        # A ping every 10 s notices a dead connection within 15 s (feature 008, R7.4).
        assert options["ping_interval"] == 10 and options["ping_timeout"] == 5
        assert options["proxy"] is None and options["compression"] is None
        assert options["ssl"].check_hostname
        return socket

    adapter = GptLiveAdapter(
        endpoint="https://approved-fixture.openai.azure.com",
        approved_hosts=frozenset({"approved-fixture.openai.azure.com"}),
        credential=Credentials(),
        admission=service,
        utc_now=clock.utc_now,
        voice="marin",
        socket_factory=connect,
    )
    assert scopes == connects == messages == []

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1, mode="speech"))
        session = await adapter.start(slot, instructions="Synthetic approved speech instructions")
        assert session.provider_session_id == "sess-live-fixture"
        assert messages[0]["session"]["model"] == "gpt-live-1"
        assert messages[0]["session"]["delegation"] == {"type": "client"}
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert observed.resources["live"].attempt.provider_session_id == session.provider_session_id
        receipt = await session.close()
        assert receipt.provider_session_id == "sess-live-fixture" and receipt.authenticated
        assert receipt.voice_seconds == 3 and receipt.owner_epoch == slot.owner_epoch
        assert socket.closed == 1 and len(connects) == 1
        assert scopes == ["https://ai.azure.com/.default"]
        settled = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert settled.resources["live"].settled == settled.resources["live"].attempted == 1
        assert settled.closure_receipt == receipt

    asyncio.run(scenario())


def test_gpt_live_unknown_connect_retries_once_and_never_claims_zero_allocation(
    admission_case, monkeypatch
):
    from types import SimpleNamespace

    from caller_runtime.adapters import gpt_live
    from caller_runtime.adapters.gpt_live import GptLiveAdapter
    from caller_runtime.domain.conversation import UNCONFIRMED_PREFIX
    from caller_runtime.observability import Telemetry

    service, repository, container, clock, permit, cache = admission_case
    monkeypatch.setattr(gpt_live, "SECOND_ATTEMPT_PAUSE_SECONDS", 0.01)
    attempts = []
    telemetry = Telemetry("caller-runtime", "local")

    class Credentials:
        async def get_token(self, scope):
            return SimpleNamespace(
                token="synthetic-live-token", expires_on=clock.utc_now().timestamp() + 900
            )

    async def unknown(url, **options):
        attempts.append(True)
        raise RuntimeError("synthetic-private-live-connect-details")

    adapter = GptLiveAdapter(
        endpoint="https://approved-fixture.openai.azure.com",
        approved_hosts=frozenset({"approved-fixture.openai.azure.com"}),
        credential=Credentials(),
        admission=service,
        utc_now=clock.utc_now,
        voice="marin",
        socket_factory=unknown,
        telemetry=telemetry,
    )

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1, mode="speech"))
        with pytest.raises(PermissionError, match="live_unavailable") as failure:
            await adapter.start(slot, instructions="Synthetic instructions")
        assert "synthetic-private" not in str(failure.value)
        assert attempts == [True, True]
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert observed.live_ever_attempted and observed.attempted_through == 2
        # The first attempt is settled as unconfirmed, and the second one is still open.
        assert observed.settled_through == 1 and observed.closure_receipt is None
        assert observed.resources["live"].settlement_ref.startswith(UNCONFIRMED_PREFIX)
        # The diagnostic names the stage, never the provider's text.
        failures = [e for e in telemetry.events if e["event"] == "test.live.failure"]
        assert [(e["error_class"], e["error_code"]) for e in failures] == [
            ("RuntimeError", "connect")
        ]
        assert "synthetic-private" not in json.dumps(telemetry.events)

    asyncio.run(scenario())


def test_live_provider_binding_requires_dispatched_exact_intent_and_never_rebinds(admission_case):
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1, mode="speech"))
        intent = await service.begin_attempt(
            slot.session_id, slot.owner_epoch, kind="live", binding_hash="d" * 64, generation=1
        )
        with pytest.raises(AdmissionError):
            await service.bind_live_session(intent, provider_session_id="sess-fixture")

        async def connected():
            return True

        await service.perform(intent, connected)
        bound = await service.bind_live_session(intent, provider_session_id="sess-fixture")
        assert bound.provider_session_id == "sess-fixture" and bound.attempt_id == intent.attempt_id
        assert (await service.bind_live_session(bound, provider_session_id="sess-fixture")) == bound
        with pytest.raises(AdmissionError):
            await service.bind_live_session(bound, provider_session_id="sess-foreign")
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert observed.resources["live"].attempt == bound

    asyncio.run(scenario())


def test_gpt_live_wrong_started_configuration_retains_unknown_attempt_without_receipt(
    admission_case,
):
    from types import SimpleNamespace

    from caller_runtime.adapters.gpt_live import GptLiveAdapter
    from caller_runtime.observability import Telemetry

    service, repository, container, clock, permit, cache = admission_case
    telemetry = Telemetry("caller-runtime", "local")

    class Credentials:
        async def get_token(self, scope):
            return SimpleNamespace(
                token="synthetic-live-token", expires_on=clock.utc_now().timestamp() + 900
            )

    class Socket:
        closed = 0
        configuration = None

        async def send(self, raw):
            self.configuration = json.loads(raw)["session"]

        async def recv(self):
            return json.dumps(
                {
                    "type": "session.started",
                    "session": {
                        "id": "sess-wrong-fixture",
                        **self.configuration,
                        "delegation": {"type": "responses"},
                    },
                }
            )

        async def close(self):
            self.closed += 1

    socket = Socket()

    async def connect(url, **options):
        return socket

    adapter = GptLiveAdapter(
        endpoint="https://approved-fixture.openai.azure.com",
        approved_hosts=frozenset({"approved-fixture.openai.azure.com"}),
        credential=Credentials(),
        admission=service,
        utc_now=clock.utc_now,
        voice="marin",
        socket_factory=connect,
        telemetry=telemetry,
    )

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1, mode="speech"))
        with pytest.raises(PermissionError, match="live_unavailable"):
            await adapter.start(slot, instructions="Synthetic voice instructions")
        observed = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert observed.live_ever_attempted and observed.settled_through == 0
        assert observed.resources["live"].attempt.provider_session_id is None
        assert observed.closure_receipt is None and socket.closed == 1
        failures = [e for e in telemetry.events if e["event"] == "test.live.failure"]
        assert [(e["error_class"], e["error_code"]) for e in failures] == [
            ("ValueError", "changed_live_configuration")
        ]

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "error,code",
    [
        (
            {"code": "rate_limit_exceeded", "message": "Synthetic private detail"},
            "provider_rate_limit_exceeded",
        ),
        ({"code": "Not A Code", "message": "Synthetic private detail"}, "live_provider_error"),
    ],
)
def test_gpt_live_start_refused_by_the_provider_names_only_its_fixed_code(
    admission_case, monkeypatch, error, code
):
    from types import SimpleNamespace

    from caller_runtime.adapters import gpt_live
    from caller_runtime.adapters.gpt_live import GptLiveAdapter
    from caller_runtime.observability import Telemetry

    service, repository, container, clock, permit, cache = admission_case
    monkeypatch.setattr(gpt_live, "SECOND_ATTEMPT_PAUSE_SECONDS", 0.01)
    telemetry = Telemetry("caller-runtime", "local")

    class Credentials:
        async def get_token(self, scope):
            return SimpleNamespace(
                token="synthetic-live-token", expires_on=clock.utc_now().timestamp() + 900
            )

    class Socket:
        closed = 0

        async def send(self, raw):
            pass

        async def recv(self):
            return json.dumps({"type": "error", "error": error})

        async def close(self):
            self.closed += 1

    sockets = []

    async def connect(url, **options):
        sockets.append(Socket())
        return sockets[-1]

    adapter = GptLiveAdapter(
        endpoint="https://approved-fixture.openai.azure.com",
        approved_hosts=frozenset({"approved-fixture.openai.azure.com"}),
        credential=Credentials(),
        admission=service,
        utc_now=clock.utc_now,
        voice="marin",
        socket_factory=connect,
        telemetry=telemetry,
    )

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1, mode="speech"))
        with pytest.raises(PermissionError, match="live_unavailable"):
            await adapter.start(slot, instructions="Synthetic voice instructions")
        failures = [e for e in telemetry.events if e["event"] == "test.live.failure"]
        assert [(e["error_class"], e["error_code"]) for e in failures] == [("ValueError", code)]
        assert "Synthetic private" not in json.dumps(telemetry.events) and [
            socket.closed for socket in sockets
        ] == [1, 1]

    asyncio.run(scenario())


@pytest.mark.parametrize("attempted", [False, True])
def test_resource_cleanup_verifier_requires_independent_matching_disposal_and_settlement(
    admission_case, attempted
):
    from caller_runtime.domain.conversation import CleanupObservation
    from caller_runtime.services.cleanup import ResourceCleanupVerifier

    service, repository, container, clock, permit, cache = admission_case
    observations = []

    async def observe(slot, deadline):
        assert deadline > asyncio.get_running_loop().time()
        return observations[-1] if observations else None

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        if attempted:
            intent = await service.begin_attempt(
                slot.session_id, slot.owner_epoch, kind="model", binding_hash="1" * 64, generation=1
            )

            async def completed():
                return "synthetic-complete"

            await service.perform(intent, completed)
            await service.settle_attempt(intent, settlement_ref="model-observed")
        terminal = await service.mark_terminal(slot.session_id, slot.owner_epoch)
        evidence = cleanup_for(
            terminal, clock.utc_now(), kind="work_disposed" if attempted else "no_external_attempt"
        )
        verifier = ResourceCleanupVerifier(observe=observe, utc_now=clock.utc_now)
        deadline = asyncio.get_running_loop().time() + 1
        assert await verifier.verify(terminal, evidence, deadline) == "unknown"
        observation = CleanupObservation(
            sessionId=terminal.session_id,
            mode=terminal.mode,
            ownerId=terminal.owner_id,
            ownerEpoch=terminal.owner_epoch,
            observedAt=clock.utc_now(),
            disposalRef=evidence.disposal_ref,
            settlementRef=evidence.settlement_ref,
            resources=terminal.resources,
            closure=None,
            disposed=True,
        )
        observations.append(observation)
        assert await verifier.verify(terminal, evidence, deadline) == "verified"
        observations.append(observation.model_copy(update={"disposal_ref": "foreign-disposal"}))
        assert await verifier.verify(terminal, evidence, deadline) == "rejected"
        observations.clear()
        assert await verifier.verify(terminal, evidence, deadline) == "unknown"
        assert len((await repository.read(deadline=deadline)).authority.slots) == 1

    asyncio.run(scenario())


@pytest.mark.parametrize("persisted_before_cancel", [False, True])
def test_live_close_confirms_receipt_settlement_after_reader_cancellation(
    live_case, monkeypatch, persisted_before_cancel
):
    from caller_runtime.services.cleanup import CleanupObservations, ResourceCleanupVerifier
    from tests.doubles import live_closed

    service, repository, clock, socket, opened = live_case

    async def scenario():
        original, segment = await opened()
        observations = CleanupObservations(owner_id=service.owner_id, utc_now=clock.utc_now)

        async def disposed():
            return segment.disposed

        observations.register(original, disposed=disposed)
        monkeypatch.setattr(segment.adapter, "_settlement_observer", observations)
        entered, release = asyncio.Event(), asyncio.Event()
        original_settle = service.settle_attempt
        calls = []

        async def blocked_settle(intent, **keywords):
            calls.append(keywords["settlement_ref"])
            result = await original_settle(intent, **keywords) if persisted_before_cancel else None
            entered.set()
            await release.wait()
            return result if persisted_before_cancel else await original_settle(intent, **keywords)

        monkeypatch.setattr(service, "settle_attempt", blocked_settle)
        await socket.events.put(live_closed(socket.start, "sess-case-fixture", 3))
        reader = asyncio.create_task(segment.next_event())
        await asyncio.wait_for(entered.wait(), 1)
        reader.cancel()
        with pytest.raises(asyncio.CancelledError):
            await reader
        await service.mark_terminal(original.session_id, original.owner_epoch)
        release.set()
        receipt = await segment.close()
        deadline = asyncio.get_running_loop().time() + 1
        terminal = (await repository.read(deadline=deadline)).authority.slots[0]
        assert terminal.resources["live"].attempted == terminal.resources["live"].settled == 1
        assert terminal.closure_receipt == receipt
        assert len(calls) == 2 and calls[0] == calls[1]
        assert socket.closed == 1 and not any(
            event["type"] == "session.close" for event in socket.sent
        )
        observed = await observations.observe(terminal, deadline)
        assert observed is not None
        verifier = ResourceCleanupVerifier(observe=observations.observe, utc_now=clock.utc_now)
        assert (
            await verifier.verify(terminal, verifier.evidence(terminal, observed), deadline)
            == "verified"
        )

    asyncio.run(scenario())


def test_live_close_retries_a_failed_closure_settlement_until_cleanup_verifies(
    live_case, monkeypatch
):
    from caller_runtime.services.admission import AdmissionError
    from caller_runtime.services.cleanup import CleanupObservations, ResourceCleanupVerifier

    service, repository, clock, socket, opened = live_case

    async def scenario():
        original, segment = await opened()
        observations = CleanupObservations(owner_id=service.owner_id, utc_now=clock.utc_now)

        async def disposed():
            return segment.disposed

        observations.register(original, disposed=disposed)
        monkeypatch.setattr(segment.adapter, "_settlement_observer", observations)
        settle = service.settle_attempt
        calls = []

        async def unavailable_once(intent, **keywords):
            calls.append(keywords["settlement_ref"])
            if len(calls) == 1:
                raise AdmissionError("authority_unavailable")
            return await settle(intent, **keywords)

        monkeypatch.setattr(service, "settle_attempt", unavailable_once)
        await service.mark_terminal(original.session_id, original.owner_epoch)
        receipt = await segment.close()
        deadline = asyncio.get_running_loop().time() + 1
        terminal = (await repository.read(deadline=deadline)).authority.slots[0]
        assert len(calls) == 2 and calls[0] == calls[1]
        assert terminal.closure_receipt == receipt
        assert terminal.resources["live"].attempted == terminal.resources["live"].settled == 1
        observed = await observations.observe(terminal, deadline)
        assert observed is not None
        verifier = ResourceCleanupVerifier(observe=observations.observe, utc_now=clock.utc_now)
        assert (
            await verifier.verify(terminal, verifier.evidence(terminal, observed), deadline)
            == "verified"
        )

    asyncio.run(scenario())


@pytest.mark.parametrize("reply", ["unsupported", "dropped"])
def test_an_unconfirmed_live_close_names_its_stage_and_fixed_code(live_case, monkeypatch, reply):
    from types import SimpleNamespace

    from caller_runtime.observability import Telemetry

    service, repository, clock, socket, opened = live_case
    telemetry = Telemetry("caller-runtime", "local")

    class Dropped(Exception):
        rcvd = SimpleNamespace(code=1006)

    async def scenario():
        original, segment = await opened()
        monkeypatch.setattr(segment.adapter, "_telemetry", telemetry)
        socket.close_reply = False
        if reply == "unsupported":
            await socket.events.put(
                json.dumps({"type": "session.synthetic_private_event", "text": "private"})
            )
        else:

            async def dropped():
                raise Dropped("synthetic private close detail")

            monkeypatch.setattr(socket, "recv", dropped)
        # The socket is closed locally and the close reports the session as unconfirmed.
        assert await segment.close() is None
        assert segment.unconfirmed and segment.disposed
        failures = [e for e in telemetry.events if e["event"] == "test.live.failure"]
        assert [(e["error_class"], e["error_code"]) for e in failures] == [
            ("ValueError", "unsupported_live_event")
            if reply == "unsupported"
            else ("Dropped", "close_await_closed_ws_1006")
        ]
        assert "private" not in json.dumps(telemetry.events)
        slot = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        # The close itself never settles; the release does it behind the fence (FR-016).
        assert slot.resources["live"].attempted > slot.resources["live"].settled

    try:
        asyncio.run(scenario())
    finally:
        telemetry.close()


@pytest.mark.parametrize("reply", ["unsupported", "dropped", "closed"])
def test_a_live_reader_failure_names_its_fixed_code(live_case, monkeypatch, reply):
    from types import SimpleNamespace

    from caller_runtime.observability import Telemetry
    from caller_runtime.services.conversation_policy import SpeechSegments
    from tests.doubles import live_closed

    service, repository, clock, socket, opened = live_case
    telemetry = Telemetry("caller-runtime", "local")

    class Dropped(Exception):
        rcvd = SimpleNamespace(code=1011)

    async def scenario():
        original, segment = await opened()
        monkeypatch.setattr(segment.adapter, "_telemetry", telemetry)
        segments = SpeechSegments(current=segment)
        if reply == "unsupported":
            await socket.events.put(
                json.dumps({"type": "session.synthetic_private_event", "text": "private"})
            )
        elif reply == "dropped":

            async def dropped():
                raise Dropped("synthetic private close detail")

            monkeypatch.setattr(socket, "recv", dropped)
        else:
            await socket.events.put(live_closed(socket.start, "sess-case-fixture", 3))
        # Two voice tests on int ended this way with no named cause (17:44 and 17:45 UTC).
        with pytest.raises(PermissionError, match="live_unavailable"):
            await segments.next_event()
        failures = [e for e in telemetry.events if e["event"] == "test.live.failure"]
        assert [(e["error_class"], e["error_code"]) for e in failures] == [
            {
                "unsupported": ("ValueError", "unsupported_live_event"),
                "dropped": ("Dropped", "read_ws_1011"),
                "closed": ("LiveClosed", "closed_close_requested"),
            }[reply]
        ]
        assert "private" not in json.dumps(telemetry.events)

    try:
        asyncio.run(scenario())
    finally:
        telemetry.close()


@pytest.mark.parametrize(("received", "code"), [(1011, "send_ws_1011"), (None, "send")])
def test_a_failed_send_to_the_voice_is_named_once_and_hides_no_failed_read(
    live_case, monkeypatch, received, code
):
    from types import SimpleNamespace

    from caller_runtime.observability import Telemetry

    service, repository, clock, socket, opened = live_case
    telemetry = Telemetry("caller-runtime", "local")

    class Dropped(Exception):
        rcvd = None if received is None else SimpleNamespace(code=received)

    async def dropped(*_):
        raise Dropped("synthetic private close detail")

    def named():
        failures = [e for e in telemetry.events if e["event"] == "test.live.failure"]
        return [(e["error_class"], e["error_code"]) for e in failures]

    async def scenario():
        original, segment = await opened()
        monkeypatch.setattr(segment.adapter, "_telemetry", telemetry)
        monkeypatch.setattr(socket, "send", dropped)
        for _ in range(2):
            with pytest.raises(PermissionError, match="live_unavailable"):
                await segment.send_audio(b"\x01\x00" * 480)
        with pytest.raises(PermissionError, match="live_context_unavailable"):
            await segment.append_context(None, "synthetic private words")
        assert named() == [("Dropped", code)]
        monkeypatch.setattr(socket, "recv", dropped)
        with pytest.raises(PermissionError, match="live_unavailable"):
            await segment.next_event()
        with pytest.raises(PermissionError, match="live_unavailable"):
            await segment.send_audio(b"\x01\x00" * 480)
        assert named() == [("Dropped", code), ("Dropped", code.replace("send", "read"))]
        assert "private" not in json.dumps(telemetry.events)

    try:
        asyncio.run(scenario())
    finally:
        telemetry.close()


@pytest.mark.parametrize("case", ["retired", "retired_while_sending", "refused"])
def test_a_send_of_an_ended_or_refused_session_names_no_failure(live_case, monkeypatch, case):
    from caller_runtime.observability import Telemetry

    service, repository, clock, socket, opened = live_case
    telemetry = Telemetry("caller-runtime", "local")

    async def scenario():
        original, segment = await opened()
        monkeypatch.setattr(segment.adapter, "_telemetry", telemetry)

        async def dropped(_):
            segment.retire_output()
            raise ConnectionError("synthetic private close detail")

        monkeypatch.setattr(socket, "send", dropped)
        if case == "retired":
            segment.retire_output()
        elif case == "refused":
            await service.mark_terminal(original.session_id, original.owner_epoch)
        with pytest.raises(PermissionError):
            await segment.send_audio(b"\x01\x00" * 480)
        assert not [e for e in telemetry.events if e["event"] == "test.live.failure"]

    try:
        asyncio.run(scenario())
    finally:
        telemetry.close()


def test_a_stopped_live_reader_logs_no_failure(live_case, monkeypatch):
    from caller_runtime.observability import Telemetry

    service, repository, clock, socket, opened = live_case
    telemetry = Telemetry("caller-runtime", "local")

    async def scenario():
        original, segment = await opened()
        monkeypatch.setattr(segment.adapter, "_telemetry", telemetry)
        await service.mark_terminal(original.session_id, original.owner_epoch)
        with pytest.raises(PermissionError, match="live_unavailable"):
            await segment.next_event()
        assert not [e for e in telemetry.events if e["event"] == "test.live.failure"]

    try:
        asyncio.run(scenario())
    finally:
        telemetry.close()


def test_cleanup_observation_source_uses_actual_bound_live_close_and_owned_disposal(
    live_case, monkeypatch
):
    from caller_runtime.services.cleanup import CleanupObservations, ResourceCleanupVerifier

    service, repository, clock, socket, opened = live_case

    async def scenario():
        original, segment = await opened()
        observations = CleanupObservations(owner_id=service.owner_id, utc_now=clock.utc_now)

        async def disposed():
            return segment.disposed

        observations.register(original, disposed=disposed)
        monkeypatch.setattr(segment.adapter, "_settlement_observer", observations)
        terminal = await service.mark_terminal(original.session_id, original.owner_epoch)
        deadline = asyncio.get_running_loop().time() + 1
        assert await observations.observe(terminal, deadline) is None
        receipt = await segment.close()
        terminal = (await repository.read(deadline=deadline)).authority.slots[0]
        observed = await observations.observe(terminal, deadline)
        assert observed is not None and observed.closure == receipt
        verifier = ResourceCleanupVerifier(observe=observations.observe, utc_now=clock.utc_now)
        evidence = verifier.evidence(terminal, observed)
        assert evidence.kind == "speech_session_closed"
        assert await verifier.verify(terminal, evidence, deadline) == "verified"
        lost = CleanupObservations(owner_id=service.owner_id, utc_now=clock.utc_now)
        assert (
            await ResourceCleanupVerifier(observe=lost.observe, utc_now=clock.utc_now).verify(
                terminal, evidence, deadline
            )
            == "unknown"
        )

    asyncio.run(scenario())


def test_released_old_id_is_idempotent_even_when_five_new_local_slots_exist(admission_case):
    service, repository, container, clock, permit, cache = admission_case

    class Verifier:
        async def verify(self, slot, evidence, deadline):
            return "verified"

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        original = await service.reserve(permit(1))
        terminal = await service.mark_terminal(original.session_id, original.owner_epoch)
        evidence = cleanup_for(terminal, clock.utc_now())
        assert await recovery_service(admission_case, Verifier()).release(
            original.session_id, original.owner_epoch, evidence
        )
        for index in range(2, 7):
            await service.reserve(permit(index, actor="new-manager-" + str(index)))
        assert await service.release(original.session_id, original.owner_epoch, evidence)
        assert (
            len(
                (
                    await repository.read(deadline=asyncio.get_running_loop().time() + 1)
                ).authority.slots
            )
            == 5
        )

    asyncio.run(scenario())


@pytest.fixture
def signed_test_permit(admission_case):
    import jwt
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    service, repository, container, clock, permit, cache = admission_case
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )

    def sign(changes=None, headers=None, algorithm="RS256"):
        document = permit(1).model_dump(mode="json", by_alias=True) | (changes or {})
        return jwt.encode(
            document,
            key if algorithm == "RS256" else "synthetic-hmac-key-not-used-by-verifier-32",
            algorithm=algorithm,
            headers={"kid": "manager-fixture-key"} | (headers or {}),
        )

    return public, sign, clock, permit(1)


def test_fixed_rs256_permit_verifies_only_explicit_owner_metadata_and_injected_clock(
    signed_test_permit,
):
    from caller_runtime.adapters.identity import TestPermitVerifier

    public, sign, clock, expected = signed_test_permit
    verifier = TestPermitVerifier(
        issuer=expected.issuer,
        audience=expected.audience,
        keys={"manager-fixture-key": public},
        utc_now=clock.utc_now,
        max_clock_skew_seconds=0,
    )
    raw = sign()
    actual = asyncio.run(verifier.verify(raw))
    assert actual == expected and actual.actor_key == expected.actor_key
    clock.advance(10)
    with pytest.raises(PermissionError, match="invalid_test_permit"):
        asyncio.run(verifier.verify(raw))


@pytest.mark.parametrize(
    "fault",
    [
        "algorithm",
        "key-url",
        "unknown-key",
        "issuer",
        "audience",
        "missing-session",
        "future",
        "oversized",
        "signature",
    ],
)
def test_fixed_rs256_permit_rejects_untrusted_signature_binding_or_shape(signed_test_permit, fault):
    from caller_runtime.adapters.identity import TestPermitVerifier

    public, sign, clock, expected = signed_test_permit
    verifier = TestPermitVerifier(
        issuer=expected.issuer,
        audience=expected.audience,
        keys={"manager-fixture-key": public},
        utc_now=clock.utc_now,
        max_clock_skew_seconds=0,
    )
    changes, headers, algorithm = {}, {}, "RS256"
    if fault == "algorithm":
        algorithm = "HS256"
    elif fault == "key-url":
        headers["jku"] = "https://untrusted.fixture.example/keys"
    elif fault == "unknown-key":
        headers["kid"] = "foreign-key"
    elif fault in {"issuer", "audience"}:
        changes["iss" if fault == "issuer" else "aud"] = "foreign-binding"
    elif fault == "missing-session":
        changes["managementSessionDigest"] = ""
    elif fault == "future":
        changes["iat"] = expected.issued_epoch + 5
        changes["issuedAt"] = (expected.issued_at + timedelta(seconds=5)).isoformat()
    raw = "x" * 6145 if fault == "oversized" else sign(changes, headers, algorithm)
    if fault == "signature":
        header, payload, signature = raw.split(".")
        raw = ".".join((header, payload, ("A" if signature[0] != "A" else "B") + signature[1:]))
    with pytest.raises(PermissionError, match="invalid_test_permit") as failure:
        asyncio.run(verifier.verify(raw))
    assert "foreign-binding" not in str(failure.value)


def test_admission_retains_exact_pin_when_publication_refreshes_during_reservation(
    admission_case, runtime_revision_v2, monkeypatch
):
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        expected = cache.pin()
        replace = repository.replace
        refreshed = []

        async def change_publication(current, candidate, *, deadline, **options):
            result = await replace(current, candidate, deadline=deadline, **options)
            if not refreshed:
                cache.install(runtime_revision_v2(2), etag='"published-second"')
                refreshed.append(True)
            return result

        monkeypatch.setattr(repository, "replace", change_publication)
        slot = await service.reserve(permit(1))
        assert cache.pin().revision_id != slot.revision_id
        pinned = service.snapshot_for(slot)
        assert pinned is expected and pinned.revision_id == slot.revision_id
        assert pinned.graph_hash == slot.graph_hash and pinned.policy_hash == slot.policy_hash
        with pytest.raises(AdmissionError, match="stale_owner"):
            recovery_service(admission_case, None).snapshot_for(slot)

    asyncio.run(scenario())


def cleanup_for(slot, now, kind="no_external_attempt"):
    from caller_runtime.domain.conversation import CleanupEvidence

    return CleanupEvidence.model_validate_json(
        json.dumps(
            {
                "kind": kind,
                "sessionId": slot.session_id,
                "mode": slot.mode,
                "ownerId": slot.owner_id,
                "ownerEpoch": slot.owner_epoch,
                "attemptWatermark": slot.attempted_through,
                "observedAt": now.isoformat(),
                "disposalRef": "disposal-fixture",
                "settlementRef": "settled-fixture" if kind != "no_external_attempt" else None,
            }
        )
    )


def recovery_service(admission_case, verifier):
    from caller_runtime.services.admission import TestAdmissionService

    _service, repository, _container, clock, _permit, cache = admission_case
    return TestAdmissionService(
        repository=repository,
        configuration=cache,
        owner_id="independent-cleanup-owner",
        utc_now=clock.utc_now,
        monotonic=clock.monotonic,
        max_clock_skew_seconds=0,
        cleanup_verifier=verifier,
    )


def test_zero_attempt_terminal_start_releases_only_after_independent_disposal_verification(
    admission_case,
):
    class Verifier:
        calls = []

        async def verify(self, slot, evidence, deadline):
            self.calls.append((slot.session_id, evidence.kind, deadline))
            return "verified"

    service, repository, container, clock, permit, cache = admission_case
    verifier = Verifier()

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        terminal = await service.mark_terminal(slot.session_id, slot.owner_epoch)
        recovery = recovery_service(admission_case, verifier)
        assert await recovery.release(
            slot.session_id, slot.owner_epoch, cleanup_for(terminal, clock.utc_now())
        )
        assert (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots == []
        assert len(verifier.calls) == 1
        assert (await service.reserve(permit(2))).session_id != slot.session_id

    asyncio.run(scenario())


def test_unknown_cleanup_or_cancelled_work_retains_capacity_without_live_allocation(admission_case):
    class Unknown:
        async def verify(self, slot, evidence, deadline):
            return "unknown"

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        terminal = await service.mark_terminal(slot.session_id, slot.owner_epoch)
        recovery = recovery_service(admission_case, Unknown())
        assert not await recovery.release(
            slot.session_id, slot.owner_epoch, cleanup_for(terminal, clock.utc_now())
        )
        retained = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert (
            retained.terminal_fence
            and retained.cleanup_evidence is None
            and not retained.live_ever_attempted
        )

    asyncio.run(scenario())


def test_text_work_requires_definitive_settlement_and_no_live_receipt_before_restart(
    admission_case,
):
    class Verified:
        async def verify(self, slot, evidence, deadline):
            return "verified"

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        attempt = await service.begin_attempt(
            slot.session_id, slot.owner_epoch, kind="model", binding_hash="d" * 64, generation=1
        )
        terminal = await service.mark_terminal(slot.session_id, slot.owner_epoch)
        recovery = recovery_service(admission_case, Verified())
        evidence = cleanup_for(terminal, clock.utc_now(), "work_disposed")
        assert not await recovery.release(slot.session_id, slot.owner_epoch, evidence)
        settled = await service.settle_attempt(attempt, settlement_ref="settled-fixture")
        assert settled.settled_through == settled.attempted_through == 1
        assert not settled.live_ever_attempted and settled.closure_receipt is None
        assert await recovery.release(
            slot.session_id,
            slot.owner_epoch,
            cleanup_for(settled, clock.utc_now(), "work_disposed"),
        )
        assert await recovery.release(
            slot.session_id,
            slot.owner_epoch,
            cleanup_for(settled, clock.utc_now(), "work_disposed"),
        )
        assert (
            len(
                (
                    await repository.read(deadline=asyncio.get_running_loop().time() + 1)
                ).authority.slots
            )
            == 0
        )
        assert (await service.reserve(permit(2))).session_id != slot.session_id

    asyncio.run(scenario())


def test_cleanup_after_expired_login_and_lifetime_uses_separate_budget(admission_case):
    class Verified:
        async def verify(self, slot, evidence, deadline):
            assert 0 < deadline - asyncio.get_running_loop().time() <= 10
            return "verified"

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        clock.advance(1000)
        terminal = await service.mark_terminal(slot.session_id, slot.owner_epoch)
        recovery = recovery_service(admission_case, Verified())
        assert await recovery.release(
            slot.session_id, slot.owner_epoch, cleanup_for(terminal, clock.utc_now())
        )

    asyncio.run(scenario())


def test_restart_recovery_can_only_fence_cleanup_and_never_adopt_business_session(admission_case):
    class Verified:
        async def verify(self, slot, evidence, deadline):
            return "verified"

    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1))
        recovery = recovery_service(admission_case, Verified())
        with pytest.raises(AdmissionError, match="stale_owner"):
            await recovery.begin_attempt(
                slot.session_id, slot.owner_epoch, kind="model", binding_hash="d" * 64, generation=1
            )
        terminal = await recovery.fence_for_cleanup(slot.session_id, slot.owner_epoch)
        assert terminal.owner_id == slot.owner_id and terminal.terminal_fence
        assert await recovery.release(
            slot.session_id, slot.owner_epoch, cleanup_for(terminal, clock.utc_now())
        )

    asyncio.run(scenario())


def test_local_tracking_is_pruned_only_after_verified_authority_removal(admission_case):
    class Verified:
        async def verify(self, slot, evidence, deadline):
            return "verified"

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        for number in range(1, 13):
            slot = await service.reserve(permit(number))
            terminal = await service.mark_terminal(slot.session_id, slot.owner_epoch)
            recovery = recovery_service(admission_case, Verified())
            assert await recovery.release(
                slot.session_id, slot.owner_epoch, cleanup_for(terminal, clock.utc_now())
            )
        await service.reserve(permit(13))
        assert len(service._locks) == len(service._terminal) == len(service._startup) == 1

    asyncio.run(scenario())


def test_authority_read_missing_is_strong_and_never_implicitly_initializes(authority_store):
    from caller_runtime.adapters.admission_repository import AuthorityUnavailable

    repository, container = authority_store
    assert container.calls == []

    async def scenario():
        with pytest.raises(AuthorityUnavailable, match="test_authority_unavailable"):
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)

    asyncio.run(scenario())
    assert len(container.calls) == 1 and container.calls[0][0] == "read"
    assert container.calls[0][1] == "browser-test-authority-v1"
    assert container.calls[0][2]["partition_key"] == "browser-test-authority-v1"
    assert container.calls[0][2]["initial_headers"] == {"x-ms-consistency-level": "Strong"}
    assert container.records == {}


def test_authority_explicit_initialization_is_idempotent_and_detached(
    authority_store, conversation_clock
):
    from caller_runtime.adapters.admission_repository import TestAdmissionRepository

    repository, container = authority_store

    async def scenario():
        deadline = asyncio.get_running_loop().time() + 1
        first = await repository.initialize(now=conversation_clock.utc_now(), deadline=deadline)
        first.authority.consumed_nonces["f" * 64] = conversation_clock.utc_now() + timedelta(
            seconds=30
        )
        second = await repository.initialize(now=conversation_clock.utc_now(), deadline=deadline)
        assert first.etag == second.etag and second.authority.slots == []
        assert second.authority.consumed_nonces == {}
        assert container.records["browser-test-authority-v1"]["ttl"] == -1
        assert len(container.records) == 1
        reconstructed = TestAdmissionRepository(container=container)
        assert (await reconstructed.read(deadline=deadline)).authority == second.authority
        for operation, _, keywords in container.calls:
            if operation == "create":
                assert keywords["retry_write"] == 0
                assert keywords["enable_automatic_id_generation"] is False

    asyncio.run(scenario())


def test_repeated_authority_views_isolate_mutable_slot_and_owner_state(admission_case):
    service, repository, _, clock, permit, _ = admission_case

    async def scenario():
        deadline = asyncio.get_running_loop().time() + 5
        await repository.initialize(now=clock.utc_now(), deadline=deadline)
        slot = await service.reserve(permit(1), text_id="chat")
        current = await repository.read(deadline=deadline)
        detached = current.authority
        detached.slots[0].resources.clear()
        detached.slots.clear()
        detached.owners.clear()
        detached.consumed_nonces.clear()
        assert current.authority.slots == [slot]
        assert current.authority.owners and current.authority.consumed_nonces
        slot_view = current.slot(slot.session_id)
        assert slot_view == slot
        assert current.slot_owner_ids == {slot.owner_id}
        slot_view.resources.clear()
        assert current.slot(slot.session_id).resources
        assert current.authority == (await repository.read(deadline=deadline)).authority

    asyncio.run(scenario())


def test_authority_revalidates_nested_candidate_before_writing(admission_case):
    from caller_runtime.adapters.admission_repository import AuthorityUnavailable

    service, repository, container, clock, permit, _ = admission_case

    async def scenario():
        deadline = asyncio.get_running_loop().time() + 5
        await repository.initialize(now=clock.utc_now(), deadline=deadline)
        slot = await service.reserve(permit(1), text_id="chat")
        current = await repository.read(deadline=deadline)
        candidate = current.authority
        candidate.slots[0].resources["model"] = slot.resources["model"].model_copy(
            update={"attempted": 1}
        )
        before = len(container.calls)
        with pytest.raises(AuthorityUnavailable):
            await repository.replace(current, candidate, deadline=deadline)
        assert len(container.calls) == before
        assert (await repository.read(deadline=deadline)).authority.slots == [slot]

    asyncio.run(scenario())


def test_authority_write_response_is_checked_even_when_values_compare_equal(
    admission_case, monkeypatch
):
    from caller_runtime.adapters.admission_repository import AuthorityUnavailable

    service, repository, container, clock, permit, _ = admission_case

    async def scenario():
        deadline = asyncio.get_running_loop().time() + 5
        await repository.initialize(now=clock.utc_now(), deadline=deadline)
        await service.reserve(permit(1), text_id="chat")
        current = await repository.read(deadline=deadline)
        replace = container.replace_item

        async def corrupt(**kwargs):
            response = await replace(**kwargs)
            # True compares equal to generation 1 in a dict, but is invalid on the wire.
            response["slots"][0]["generation"] = True
            return response

        monkeypatch.setattr(container, "replace_item", corrupt)
        with pytest.raises(AuthorityUnavailable):
            await repository.replace(current, current.authority, deadline=deadline)
        reloaded = await repository.read(deadline=deadline)
        assert reloaded.etag != current.etag
        assert reloaded.authority == current.authority

    asyncio.run(scenario())


def test_admission_updates_preserve_only_unexpired_stored_predecessors(admission_case):
    service, repository, container, clock, permit, _ = admission_case

    async def scenario():
        deadline = asyncio.get_running_loop().time() + 5
        await repository.initialize(now=clock.utc_now(), deadline=deadline)
        row = container.records["browser-test-authority-v1"]
        until = clock.utc_now() + timedelta(seconds=2)
        row["releasedTurns"] = [{"key": "chat", "nonce": "a" * 32, "until": until.isoformat()}]
        slot = await service.reserve(permit(1), text_id="chat")
        assert slot.text_order.predecessors == ("a" * 32,)
        current = await repository.read(deadline=deadline)
        forged = current.authority.model_copy(update={"released_turns": ()})
        saved = await repository.replace(current, forged, deadline=deadline)
        assert saved.authority.released_turns == current.authority.released_turns
        row = container.records["browser-test-authority-v1"]
        row["releasedTurns"][0]["nonce"] = "b" * 32
        updated = await repository.read(deadline=deadline)
        assert updated.authority.released_turns[0].nonce == "b" * 32
        assert saved.authority.released_turns[0].nonce == "a" * 32
        clock.advance(2)
        ready = await service.mark_ready(slot.session_id, slot.owner_epoch)
        assert ready.text_order == slot.text_order
        assert not (await repository.read(deadline=deadline)).authority.released_turns

    asyncio.run(scenario())


def test_authority_conditional_replace_never_overwrites_another_instance(
    authority_store, conversation_clock
):
    from caller_runtime.adapters.admission_repository import (
        AuthorityConflict,
        TestAdmissionRepository,
    )
    from caller_runtime.domain.conversation import TestAuthority

    repository, container = authority_store

    async def scenario():
        deadline = asyncio.get_running_loop().time() + 1
        current = await repository.initialize(now=conversation_clock.utc_now(), deadline=deadline)
        other = TestAdmissionRepository(container=container)
        stale = await other.read(deadline=deadline)
        first = current.authority.model_dump(mode="json", by_alias=True)
        first["consumedNonces"]["a" * 64] = (
            conversation_clock.utc_now() + timedelta(seconds=30)
        ).isoformat()
        saved = await repository.replace(
            current, TestAuthority.model_validate_json(json.dumps(first)), deadline=deadline
        )
        second = stale.authority.model_dump(mode="json", by_alias=True)
        second["consumedNonces"]["b" * 64] = first["consumedNonces"]["a" * 64]
        with pytest.raises(AuthorityConflict, match="test_authority_conflict"):
            await other.replace(
                stale, TestAuthority.model_validate_json(json.dumps(second)), deadline=deadline
            )
        assert (await repository.read(deadline=deadline)).authority == saved.authority
        writes = [call for call in container.calls if call[0] == "replace"]
        assert all(call[2]["retry_write"] == 0 for call in writes)

    asyncio.run(scenario())


def test_corrupt_authority_never_resets_or_reflects_store_content(
    authority_store, conversation_clock
):
    from caller_runtime.adapters.admission_repository import AuthorityUnavailable

    repository, container = authority_store

    async def scenario():
        deadline = asyncio.get_running_loop().time() + 1
        await repository.initialize(now=conversation_clock.utc_now(), deadline=deadline)
        container.records["browser-test-authority-v1"]["transcript"] = (
            "synthetic-private-corrupt-store"
        )
        before = copy.deepcopy(container.records)
        with pytest.raises(AuthorityUnavailable) as failure:
            await repository.read(deadline=deadline)
        assert "synthetic-private" not in str(failure.value)
        with pytest.raises(AuthorityUnavailable):
            await repository.initialize(now=conversation_clock.utc_now(), deadline=deadline)
        assert container.records == before

    asyncio.run(scenario())


def test_occupied_slot_cannot_be_removed_without_terminal_cleanup_evidence(
    authority_store, slot_document, conversation_clock
):
    from caller_runtime.adapters.admission_repository import AuthorityConflict
    from caller_runtime.domain.conversation import TestAuthority

    repository, container = authority_store

    async def scenario():
        deadline = asyncio.get_running_loop().time() + 1
        current = await repository.initialize(now=conversation_clock.utc_now(), deadline=deadline)
        document = current.authority.model_dump(mode="json", by_alias=True)
        document["slots"] = [slot_document]
        occupied = await repository.replace(
            current, TestAuthority.model_validate_json(json.dumps(document)), deadline=deadline
        )
        document["slots"] = []
        with pytest.raises(AuthorityConflict):
            await repository.replace(
                occupied, TestAuthority.model_validate_json(json.dumps(document)), deadline=deadline
            )
        assert len((await repository.read(deadline=deadline)).authority.slots) == 1

    asyncio.run(scenario())


@pytest.mark.parametrize("outcome", ["lost", "cancelled"])
def test_authority_lost_or_cancelled_replace_is_reread_without_replaying_write(
    authority_store, conversation_clock, monkeypatch, outcome
):
    from caller_runtime.adapters.admission_repository import (
        AuthorityUnavailable,
        TestAdmissionRepository,
    )
    from caller_runtime.domain.conversation import TestAuthority

    repository, container = authority_store

    async def scenario():
        deadline = asyncio.get_running_loop().time() + 1
        current = await repository.initialize(now=conversation_clock.utc_now(), deadline=deadline)
        document = current.authority.model_dump(mode="json", by_alias=True)
        document["consumedNonces"]["a" * 64] = (
            conversation_clock.utc_now() + timedelta(seconds=30)
        ).isoformat()
        mutate = container.replace_item

        async def ambiguous(**keywords):
            await mutate(**keywords)
            if outcome == "cancelled":
                raise asyncio.CancelledError
            raise RuntimeError("synthetic-private-lost-write-details")

        monkeypatch.setattr(container, "replace_item", ambiguous)
        with pytest.raises(
            asyncio.CancelledError if outcome == "cancelled" else AuthorityUnavailable
        ):
            await repository.replace(
                current, TestAuthority.model_validate_json(json.dumps(document)), deadline=deadline
            )
        reconstructed = TestAdmissionRepository(container=container)
        observed = await reconstructed.read(deadline=deadline)
        assert "a" * 64 in observed.authority.consumed_nonces
        assert len([call for call in container.calls if call[0] == "replace"]) == 1

    asyncio.run(scenario())


def test_authority_unexpired_nonce_history_cannot_be_removed(authority_store, conversation_clock):
    from caller_runtime.adapters.admission_repository import AuthorityConflict
    from caller_runtime.domain.conversation import TestAuthority

    repository, container = authority_store

    async def scenario():
        deadline = asyncio.get_running_loop().time() + 1
        current = await repository.initialize(now=conversation_clock.utc_now(), deadline=deadline)
        document = current.authority.model_dump(mode="json", by_alias=True)
        document["consumedNonces"]["a" * 64] = (
            conversation_clock.utc_now() + timedelta(seconds=30)
        ).isoformat()
        current = await repository.replace(
            current, TestAuthority.model_validate_json(json.dumps(document)), deadline=deadline
        )
        document["consumedNonces"] = {}
        with pytest.raises(AuthorityConflict):
            await repository.replace(
                current, TestAuthority.model_validate_json(json.dumps(document)), deadline=deadline
            )

    asyncio.run(scenario())


def test_terminal_fence_rejects_new_external_attempt_history(
    authority_store, slot_document, conversation_clock
):
    from caller_runtime.adapters.admission_repository import AuthorityConflict
    from caller_runtime.domain.conversation import TestAuthority

    repository, container = authority_store

    async def scenario():
        deadline = asyncio.get_running_loop().time() + 1
        current = await repository.initialize(now=conversation_clock.utc_now(), deadline=deadline)
        slot = slot_document | {
            "phase": "ending",
            "terminalFence": True,
            "fencedAt": conversation_clock.utc_now().isoformat(),
        }
        document = current.authority.model_dump(mode="json", by_alias=True)
        document["slots"] = [slot]
        current = await repository.replace(
            current, TestAuthority.model_validate_json(json.dumps(document)), deadline=deadline
        )
        slot.update(
            attemptedThrough=1,
            resources={
                "model": {
                    "attempted": 1,
                    "settled": 0,
                    "attempt": {
                        "number": 1,
                        "kind": "model",
                        "sessionId": slot["sessionId"],
                        "attemptId": "attempt-late",
                        "ownerId": slot["ownerId"],
                        "ownerEpoch": 1,
                        "generation": 1,
                        "bindingHash": "d" * 64,
                        "provenanceRef": "source-fixture",
                        "recordedAt": conversation_clock.utc_now().isoformat(),
                    },
                },
                "capability": {},
                "live": {},
            },
        )
        with pytest.raises(AuthorityConflict):
            await repository.replace(
                current, TestAuthority.model_validate_json(json.dumps(document)), deadline=deadline
            )
        assert (await repository.read(deadline=deadline)).authority.slots[0].attempted_through == 0

    asyncio.run(scenario())


@pytest.fixture
def slot_document(conversation_clock):
    now = conversation_clock.utc_now()
    return {
        "sessionId": "test-fixture",
        "actorKey": "a" * 64,
        "requestId": "request-fixture",
        "mode": "text",
        "ownerId": "owner-fixture",
        "ownerEpoch": 1,
        "revisionId": "revision-fixture",
        "graphHash": "b" * 64,
        "policyHash": "c" * 64,
        "startedAt": now.isoformat(),
        "admissionDeadlineUtc": (now + timedelta(seconds=10)).isoformat(),
        "authExpiresAt": (now + timedelta(seconds=900)).isoformat(),
        "expiresAt": (now + timedelta(seconds=600)).isoformat(),
        "idleExpiresAt": (now + timedelta(seconds=120)).isoformat(),
        "activeAgentId": "welcome",
        "activeCommunityId": None,
    }


@pytest.mark.parametrize("corruption", ["future-generation", "foreign-session", "foreign-epoch"])
def test_persisted_attempt_is_bound_to_slot_owner_and_nonfuture_generation(
    slot_document, conversation_clock, corruption
):
    from pydantic import ValidationError

    from caller_runtime.domain.conversation import TestSlot

    attempt = {
        "number": 1,
        "kind": "model",
        "sessionId": slot_document["sessionId"],
        "attemptId": "attempt-fixture",
        "ownerId": slot_document["ownerId"],
        "ownerEpoch": 1,
        "generation": 1,
        "bindingHash": "d" * 64,
        "provenanceRef": "source-fixture",
        "recordedAt": conversation_clock.utc_now().isoformat(),
    }
    slot_document.update(
        attemptedThrough=1,
        resources={
            "model": {"attempted": 1, "settled": 0, "attempt": attempt},
            "capability": {},
            "live": {},
        },
    )
    assert TestSlot.model_validate_json(json.dumps(slot_document)).attempted_through == 1
    if corruption == "future-generation":
        attempt["generation"] = 2
    elif corruption == "foreign-session":
        attempt["sessionId"] = "foreign-session"
    else:
        attempt["ownerEpoch"] = 2
    with pytest.raises(ValidationError):
        TestSlot.model_validate_json(json.dumps(slot_document))


def test_slot_is_strict_metadata_and_initial_attempt_history_is_zero(slot_document):
    from caller_runtime.domain.conversation import TestSlot

    slot = TestSlot.model_validate_json(json.dumps(slot_document))
    assert slot.mode == "text" and slot.owner_epoch == 1
    assert slot.attempted_through == slot.settled_through == 0
    assert slot.live_ever_attempted is False and not slot.terminal_fence
    assert slot.expires_at - slot.started_at == timedelta(seconds=600)
    assert slot.idle_expires_at - slot.started_at == timedelta(seconds=120)
    assert set(slot.resources) == {"model", "capability", "live"}


def test_permit_metadata_preserves_original_startup_deadline_and_session_binding(
    conversation_clock,
):
    from caller_runtime.domain.conversation import StartPermit

    now = conversation_clock.utc_now()
    payload = {
        "iss": "https://management.example.invalid/test-permits",
        "aud": "runtime-fixture",
        "iat": int(now.timestamp()),
        "exp": int(now.timestamp()) + 30,
        "issuedAt": now.isoformat(),
        "admissionStartedAt": now.isoformat(),
        "admissionDeadlineUtc": (now + timedelta(seconds=10)).isoformat(),
        "tenantId": "tenant-fixture",
        "actorId": "manager-fixture",
        "mode": "text",
        "managementSessionDigest": "d" * 64,
        "requestId": "request-fixture",
        "nonce": "e" * 64,
        "authExpiresAt": (now + timedelta(seconds=900)).isoformat(),
    }
    permit = StartPermit.model_validate_json(json.dumps(payload))
    assert permit.management_session_digest == "d" * 64
    assert permit.admission_deadline_utc - permit.admission_started_at == timedelta(seconds=10)
    assert len(permit.actor_key) == 64
    other_cookie_mode = StartPermit.model_validate_json(
        json.dumps(payload | {"managementSessionDigest": "f" * 64, "mode": "speech"})
    )
    assert other_cookie_mode.actor_key == permit.actor_key
    other_actor = StartPermit.model_validate_json(
        json.dumps(payload | {"actorId": "other-manager"})
    )
    assert other_actor.actor_key != permit.actor_key
    payload["exp"] += 1
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        StartPermit.model_validate_json(json.dumps(payload))
    payload["exp"] -= 1
    payload["admissionDeadlineUtc"] = (now + timedelta(seconds=11)).isoformat()
    with pytest.raises(ValidationError):
        StartPermit.model_validate_json(json.dumps(payload))


@pytest.mark.parametrize(
    "field", ["audio", "transcript", "prompt", "toolArguments", "providerBody", "permit"]
)
def test_slot_rejects_all_content_bearing_fields_without_reflection(slot_document, field):
    from pydantic import ValidationError

    from caller_runtime.domain.conversation import TestSlot

    slot_document[field] = "synthetic-private-admission-content"
    with pytest.raises(ValidationError) as failure:
        TestSlot.model_validate_json(json.dumps(slot_document))
    assert "synthetic-private-admission-content" not in str(failure.value)


@pytest.mark.parametrize("corruption", ["lifetime", "idle", "owner-epoch", "future-ready"])
def test_slot_deadline_and_owner_invariants_reject(slot_document, corruption):
    from pydantic import ValidationError

    from caller_runtime.domain.conversation import TestSlot

    if corruption == "lifetime":
        slot_document["expiresAt"] = slot_document["authExpiresAt"]
    elif corruption == "idle":
        slot_document["idleExpiresAt"] = slot_document["authExpiresAt"]
    elif corruption == "owner-epoch":
        slot_document["ownerEpoch"] = 0
    else:
        slot_document.update(phase="active", readyAt=slot_document["authExpiresAt"])
    with pytest.raises(ValidationError):
        TestSlot.model_validate_json(json.dumps(slot_document))


@pytest.mark.parametrize("kind", ["no_external_attempt", "work_disposed"])
def test_text_cleanup_evidence_never_requires_or_fabricates_live_receipt(kind, conversation_clock):
    from caller_runtime.domain.conversation import CleanupEvidence

    evidence = CleanupEvidence.model_validate_json(
        json.dumps(
            {
                "kind": kind,
                "sessionId": "test-fixture",
                "mode": "text",
                "ownerId": "owner-fixture",
                "ownerEpoch": 1,
                "attemptWatermark": 0,
                "observedAt": conversation_clock.utc_now().isoformat(),
                "disposalRef": "disposal-fixture",
                "settlementRef": "settled-fixture" if kind == "work_disposed" else None,
                "closure": None,
            }
        )
    )
    assert evidence.closure is None and evidence.mode == "text"


def test_speech_evidence_cannot_be_substituted_for_text_or_zero_attempt(conversation_clock):
    from pydantic import ValidationError

    from caller_runtime.domain.conversation import CleanupEvidence

    with pytest.raises(ValidationError):
        CleanupEvidence.model_validate_json(
            json.dumps(
                {
                    "kind": "speech_session_closed",
                    "sessionId": "test-fixture",
                    "mode": "text",
                    "ownerId": "owner-fixture",
                    "ownerEpoch": 1,
                    "attemptWatermark": 0,
                    "observedAt": conversation_clock.utc_now().isoformat(),
                    "disposalRef": "disposal-fixture",
                    "settlementRef": "settled-fixture",
                    "closure": None,
                }
            )
        )


@pytest.mark.parametrize(
    "corruption", ["active-evidence", "foreign-owner", "wrong-mode", "future-watermark"]
)
def test_persisted_cleanup_evidence_must_match_terminal_slot_history(
    slot_document, conversation_clock, corruption
):
    from pydantic import ValidationError

    from caller_runtime.domain.conversation import TestSlot

    slot_document.update(
        phase="ending", terminalFence=True, fencedAt=conversation_clock.utc_now().isoformat()
    )
    evidence = {
        "kind": "no_external_attempt",
        "sessionId": slot_document["sessionId"],
        "mode": "text",
        "ownerId": slot_document["ownerId"],
        "ownerEpoch": 1,
        "attemptWatermark": 0,
        "observedAt": conversation_clock.utc_now().isoformat(),
        "disposalRef": "disposal-fixture",
    }
    slot_document["cleanupEvidence"] = evidence
    assert TestSlot.model_validate_json(json.dumps(slot_document)).cleanup_evidence is not None
    if corruption == "active-evidence":
        slot_document.update(phase="starting", terminalFence=False)
    elif corruption == "foreign-owner":
        evidence["ownerId"] = "foreign-owner"
    elif corruption == "wrong-mode":
        evidence["mode"] = "speech"
    else:
        evidence.update(kind="work_disposed", settlementRef="settled-fixture", attemptWatermark=1)
    with pytest.raises(ValidationError):
        TestSlot.model_validate_json(json.dumps(slot_document))


def test_authority_requires_fixed_private_partition_and_bounded_slots(
    slot_document, conversation_clock
):
    from pydantic import ValidationError

    from caller_runtime.domain.conversation import TestAuthority

    document = {
        "id": "browser-test-authority-v1",
        "sessionId": "browser-test-authority-v1",
        "schemaVersion": "1.1.0",
        "utcHighWater": conversation_clock.utc_now().isoformat(),
        "slots": [],
        "consumedNonces": {},
    }
    authority = TestAuthority.model_validate_json(json.dumps(document))
    assert authority.id == authority.session_id == "browser-test-authority-v1"
    document["slots"] = [
        dict(slot_document, sessionId=f"test-{index}", actorKey=f"{index:064x}")
        for index in range(6)
    ]
    with pytest.raises(ValidationError):
        TestAuthority.model_validate_json(json.dumps(document))
    document["slots"] = []
    document["consumedNonces"] = {
        f"{index:064x}": slot_document["authExpiresAt"] for index in range(101)
    }
    with pytest.raises(ValidationError):
        TestAuthority.model_validate_json(json.dumps(document))


# --- authority 1.1.0 transitions (feature 008) ---------------------------------------------


def transition(before, after, **options):
    """Run `verify_transition` on two authority documents; True when it is allowed."""
    from caller_runtime.adapters.admission_repository import AuthorityConflict, verify_transition
    from caller_runtime.domain.conversation import TestAuthority

    try:
        verify_transition(
            TestAuthority.load(json.dumps(before)), TestAuthority.load(json.dumps(after)), **options
        )
    except AuthorityConflict:
        return False
    return True


def test_slot_phases_move_only_forward_through_closing_and_ending():
    from tests.unit.test_conversation_slot import at, authority_document, closing, slot_document

    active = slot_document()
    closed = slot_document(phase="closing", closing=closing("inactivity", 120, 135))
    ending = slot_document(
        phase="ending",
        terminalFence=True,
        fencedAt=at(130),
        closing=closing("inactivity", 120, 135),
        generation=2,
    )
    starting = slot_document(phase="starting", readyAt=None)
    documents = {
        name: authority_document([value])
        for name, value in (
            ("starting", starting),
            ("active", active),
            ("closing", closed),
            ("ending", ending),
        )
    }
    assert transition(documents["active"], documents["closing"])
    assert transition(documents["closing"], documents["ending"])
    assert transition(
        documents["active"], documents["ending"] | {"slots": [ending | {"closing": None}]}
    )
    for before, after in (
        ("closing", "active"),
        ("active", "starting"),
        ("starting", "closing"),
        ("ending", "closing"),
    ):
        assert not transition(documents[before], documents[after]), (before, after)


def test_fence_time_and_closing_record_are_written_once():
    from tests.unit.test_conversation_slot import at, authority_document, closing, slot_document

    closed = slot_document(phase="closing", closing=closing("inactivity", 120, 135))
    ending = slot_document(
        phase="ending",
        terminalFence=True,
        fencedAt=at(130),
        closing=closing("inactivity", 120, 135),
        generation=2,
    )
    before = authority_document([ending])
    assert transition(before, before)
    assert not transition(before, authority_document([ending | {"fencedAt": at(131)}]))
    assert not transition(
        before, authority_document([ending | {"closing": closing("inactivity", 120, 134)}])
    )
    assert not transition(
        authority_document([closed]),
        authority_document([closed | {"closing": closing("inactivity", 121, 135)}]),
    )


def test_the_idle_clock_is_frozen_once_closing_begins():
    from tests.unit.test_conversation_slot import at, authority_document, closing, slot_document

    closed = slot_document(phase="closing", closing=closing("inactivity", 120, 135))
    renewed = closed | {"lastUserAt": at(125), "idleExpiresAt": at(245)}
    assert not transition(authority_document([closed]), authority_document([renewed]))
    # The handover to Goodbye still moves the agent while closing.
    goodbye = closed | {"activeAgentId": "goodbye", "agentEpoch": 2}
    assert transition(authority_document([closed]), authority_document([goodbye]))
    fenced = slot_document(
        phase="ending",
        terminalFence=True,
        fencedAt=at(130),
        closing=closing("inactivity", 120, 135),
        generation=2,
    )
    assert not transition(
        authority_document([fenced]),
        authority_document([fenced | {"activeAgentId": "goodbye"}]),
    )
    active = slot_document()
    assert transition(
        authority_document([active]),
        authority_document([active | {"lastUserAt": at(100), "idleExpiresAt": at(220)}]),
    )


def test_an_owner_changes_only_its_own_heartbeat_and_others_are_only_pruned():
    from tests.unit.test_conversation_slot import at, authority_document, slot_document

    held = slot_document(ownerId="owner-a")
    before = authority_document([held], owners={"owner-a": at(690), "owner-b": at(695)})

    def after(owners, high_water=700):
        return authority_document([held], owners=owners, utcHighWater=at(high_water))

    # Its own entry: refreshed, removed, never moved back.
    assert transition(before, after({"owner-a": at(700), "owner-b": at(695)}), writer="owner-a")
    assert transition(before, after({"owner-b": at(695)}), writer="owner-a")
    assert not transition(before, after({"owner-a": at(680), "owner-b": at(695)}), writer="owner-a")
    # Another owner's entry: never written, never added.
    assert not transition(before, after({"owner-a": at(700), "owner-b": at(700)}), writer="owner-a")
    assert not transition(
        before,
        after({"owner-a": at(700), "owner-b": at(695), "owner-c": at(700)}),
        writer="owner-a",
    )
    assert not transition(before, after({"owner-a": at(700), "owner-b": at(695)}))
    # Pruned: older than one hour, or stale beyond 20 s while the owner holds no slot.
    assert not transition(before, after({"owner-a": at(690)}, 710), writer="owner-c")
    assert transition(before, after({"owner-a": at(690)}, 716), writer="owner-c")
    assert not transition(before, after({"owner-b": at(695)}, 4289), writer="owner-c")
    assert transition(before, after({"owner-b": at(695)}, 4291), writer="owner-c")


def test_a_released_unconfirmed_slot_is_removed_only_after_its_evidence_is_written():
    from tests.unit.test_conversation_slot import (
        UNCONFIRMED,
        authority_document,
        evidence,
        unconfirmed_live_slot,
    )

    fenced = unconfirmed_live_slot()
    recorded = unconfirmed_live_slot(
        phase="cleanup_pending",
        cleanupEvidence=evidence(
            "released_unconfirmed",
            unconfirmed=["live"],
            attemptWatermark=1,
            settlementRef=UNCONFIRMED,
        ),
    )
    empty = authority_document([])
    assert not transition(authority_document([fenced]), empty)
    assert transition(authority_document([fenced]), authority_document([recorded]))
    assert transition(authority_document([recorded]), empty)


# --- slot release operations (feature 008, US1) --------------------------------------------


def test_heartbeat_writes_only_its_own_entry_and_prunes_old_ones(admission_case):
    from caller_runtime.domain.configuration import encoded
    from caller_runtime.domain.conversation import TestAuthority

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        deadline = asyncio.get_running_loop().time() + 1
        current = await repository.initialize(now=clock.utc_now(), deadline=deadline)
        # An entry of a replica that stopped an hour ago, without a slot.
        document = current.authority.model_dump(mode="json", by_alias=True)
        document["owners"] = {"replica-gone": clock.utc_now().isoformat()}
        await repository.replace(
            current,
            TestAuthority.model_validate_json(encoded(document)),
            deadline=deadline,
            writer="replica-gone",
        )
        # No slot and no entry: nothing to write.
        assert await service.heartbeat() is False
        slot = await service.reserve(permit(1))
        # The reservation itself recorded the owner's heartbeat.
        assert (await repository.read(deadline=deadline)).authority.owners == {
            "replica-gone": clock.utc_now(),
            service.owner_id: clock.utc_now(),
        }
        clock.advance(3601)
        assert await service.heartbeat() is True
        assert (await repository.read(deadline=deadline)).authority.owners == {
            service.owner_id: clock.utc_now()
        }
        fenced = await service.mark_terminal(slot.session_id, slot.owner_epoch)
        assert fenced.fenced_at == clock.utc_now()
        assert fenced.phase == "ending"

    asyncio.run(scenario())


def test_release_accepts_unconfirmed_evidence_only_after_local_disposal(admission_case):
    from caller_runtime.domain.conversation import UNCONFIRMED_PREFIX, WorkBudget
    from caller_runtime.services.admission import AdmissionError
    from caller_runtime.services.cleanup import CleanupObservations, ResourceCleanupVerifier

    service, repository, container, clock, permit, cache = admission_case
    disposal = [False]
    observations = CleanupObservations(owner_id=service.owner_id, utc_now=clock.utc_now)
    service._cleanup_verifier = ResourceCleanupVerifier(
        observe=observations.observe, utc_now=clock.utc_now
    )

    async def disposed():
        return disposal[0]

    async def scenario():
        deadline = asyncio.get_running_loop().time() + 1
        await repository.initialize(now=clock.utc_now(), deadline=deadline)
        slot = await service.reserve(permit(1))
        observations.register(slot, disposed=disposed)
        slot = await service.mark_ready(slot.session_id, slot.owner_epoch)
        now = clock.utc_now()
        work = WorkBudget(now, now + timedelta(seconds=10))
        intent = await service.begin_attempt(
            slot.session_id,
            slot.owner_epoch,
            kind="model",
            binding_hash="a" * 64,
            generation=slot.generation,
            work=work,
        )
        reference = UNCONFIRMED_PREFIX + "0001"
        # Unconfirmed settlement is refused before the fence.
        with pytest.raises(AdmissionError, match="terminal_fence_required"):
            await service.settle_attempt(intent, settlement_ref=reference)
        await service.mark_terminal(slot.session_id, slot.owner_epoch)
        observations.record(intent, reference)
        terminal = await service.settle_attempt(intent, settlement_ref=reference)
        # The model request is not disposed yet: no release.
        assert await observations.observe(terminal, deadline) is None
        disposal[0] = True
        observed = await observations.observe(terminal, deadline)
        evidence = ResourceCleanupVerifier.evidence(terminal, observed)
        assert (evidence.kind, evidence.unconfirmed) == ("released_unconfirmed", ["model"])
        assert await service.release(slot.session_id, slot.owner_epoch, evidence)
        assert (await repository.read(deadline=deadline)).authority.slots == []
        # A released session cannot write again; its writes are stale (G3).
        with pytest.raises(AdmissionError, match="stale_owner"):
            await service.check_media(slot.session_id, slot.owner_epoch, generation=2)
        from caller_runtime.api.connection import public_error

        assert public_error("stale_owner").reason == "session_stale"

    asyncio.run(scenario())


def test_limits_stay_one_slot_per_manager_and_five_slots(admission_case):
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        for number in range(1, 6):
            await service.reserve(permit(number, actor=f"manager-{number}"))
        with pytest.raises(AdmissionError, match="manager_busy"):
            await service.reserve(permit(6, actor="manager-1"))
        with pytest.raises(AdmissionError, match="capacity_unavailable"):
            await service.reserve(permit(7, actor="manager-7"))
        authority = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority
        assert len(authority.slots) == 5 and set(authority.owners) == {service.owner_id}

    asyncio.run(scenario())


# --- graceful server-side end (feature 008, US2) -------------------------------------------


async def ready_slot(service, permit, number, mode="speech"):
    slot = await service.reserve(permit(number, actor=f"manager-{number}", mode=mode))
    return await service.mark_ready(slot.session_id, slot.owner_epoch)


def test_renew_idle_restarts_the_clock_only_for_an_active_voice_test(admission_case):
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        text = await ready_slot(service, permit, 1, mode="text")
        with pytest.raises(AdmissionError, match="mode_mismatch"):
            await service.renew_idle(text.session_id, text.owner_epoch, generation=text.generation)
        starting = await service.reserve(permit(2, actor="manager-2", mode="speech"))
        with pytest.raises(AdmissionError, match="session_not_ready"):
            await service.renew_idle(
                starting.session_id, starting.owner_epoch, generation=starting.generation
            )
        slot = await ready_slot(service, permit, 3)
        clock.advance(20)
        renewed = await service.renew_idle(
            slot.session_id, slot.owner_epoch, generation=slot.generation
        )
        assert renewed.last_user_at == clock.utc_now()
        assert renewed.idle_expires_at == clock.utc_now() + timedelta(seconds=slot.idle_seconds)
        await service.begin_closing(slot.session_id, slot.owner_epoch, reason="time_limit")
        with pytest.raises(AdmissionError, match="session_closing"):
            await service.renew_idle(slot.session_id, slot.owner_epoch, generation=slot.generation)
        # `ending` and `cleanup_pending` are behind the terminal fence.
        fenced = await service.mark_terminal(slot.session_id, slot.owner_epoch)
        assert fenced.phase == "ending"
        with pytest.raises(AdmissionError, match="terminal"):
            await service.renew_idle(slot.session_id, slot.owner_epoch, generation=slot.generation)
        other = await ready_slot(service, permit, 4)
        await service.mark_terminal(other.session_id, other.owner_epoch)
        with pytest.raises(AdmissionError, match="terminal"):
            await service.renew_idle(
                other.session_id, other.owner_epoch, generation=other.generation
            )

    asyncio.run(scenario())


def test_begin_closing_starts_only_from_active_with_the_close_by_rules(admission_case):
    from caller_runtime.domain.conversation import CLOSING_GRACE, CLOSING_MARGIN
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        starting = await service.reserve(permit(1, actor="manager-1", mode="speech"))
        with pytest.raises(AdmissionError, match="session_not_active"):
            await service.begin_closing(
                starting.session_id, starting.owner_epoch, reason="inactivity"
            )
        idle = await ready_slot(service, permit, 2)
        limit = await ready_slot(service, permit, 3)
        other = await ready_slot(service, permit, 4)
        clock.advance(5)
        now = clock.utc_now()
        closed = await service.begin_closing(idle.session_id, idle.owner_epoch, reason="inactivity")
        assert closed.phase == "closing"
        assert (closed.closing.reason, closed.closing.started_at) == ("inactivity", now)
        assert closed.closing.close_by == idle.idle_expires_at + CLOSING_GRACE
        # The idle clock is frozen: `closeBy` replaces the idle limit.
        assert closed.idle_expires_at == idle.idle_expires_at
        with pytest.raises(AdmissionError, match="session_not_active"):
            await service.begin_closing(idle.session_id, idle.owner_epoch, reason="time_limit")
        closed = await service.begin_closing(
            limit.session_id, limit.owner_epoch, reason="time_limit"
        )
        assert closed.closing.close_by == limit.expires_at - CLOSING_MARGIN
        # A given `closeBy` may only be earlier than the rule.
        earlier = now + timedelta(seconds=8)
        closed = await service.begin_closing(
            other.session_id,
            other.owner_epoch,
            reason="other",
            close_by=now + timedelta(seconds=60),
        )
        assert closed.closing.close_by == now + CLOSING_GRACE
        late = await ready_slot(service, permit, 5)
        with pytest.raises(AdmissionError, match="session_expired"):
            await service.begin_closing(
                late.session_id, late.owner_epoch, reason="other", close_by=now
            )
        closed = await service.begin_closing(
            late.session_id, late.owner_epoch, reason="other", close_by=earlier
        )
        assert closed.closing.close_by == earlier
        fenced = await service.mark_terminal(late.session_id, late.owner_epoch)
        assert fenced.closing == closed.closing and fenced.fenced_at >= closed.closing.started_at

    asyncio.run(scenario())


def test_closing_gates_use_close_by_and_admit_only_the_goodbyes_model_attempt(admission_case):
    from caller_runtime.domain.conversation import WorkBudget
    from caller_runtime.services.admission import AdmissionError

    service, repository, container, clock, permit, cache = admission_case

    def work(seconds=5):
        now = clock.utc_now()
        return WorkBudget(now, now + timedelta(seconds=seconds))

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await ready_slot(service, permit, 1)
        clock.advance(slot.idle_seconds - 2)
        before = work()
        # The idle goodbye starts just before the idle limit.
        clock.advance(1)
        closed = await service.begin_closing(slot.session_id, slot.owner_epoch, reason="inactivity")
        # Work accepted before the closing began is refused.
        with pytest.raises(AdmissionError, match="session_closing"):
            await service.begin_attempt(
                slot.session_id,
                slot.owner_epoch,
                kind="model",
                binding_hash="a" * 64,
                generation=slot.generation,
                work=before,
            )
        goodbye = work()
        with pytest.raises(AdmissionError, match="session_closing"):
            await service.begin_attempt(
                slot.session_id,
                slot.owner_epoch,
                kind="live",
                binding_hash="b" * 64,
                generation=slot.generation,
                work=goodbye,
            )
        intent = await service.begin_attempt(
            slot.session_id,
            slot.owner_epoch,
            kind="model",
            binding_hash="a" * 64,
            generation=slot.generation,
            work=goodbye,
        )
        assert intent.kind == "model"
        service.goodbye_done(slot.session_id)
        with pytest.raises(AdmissionError, match="session_closing"):
            await service.begin_attempt(
                slot.session_id,
                slot.owner_epoch,
                kind="model",
                binding_hash="c" * 64,
                generation=slot.generation,
                work=work(),
            )
        # Past the idle limit, media still pass until `closeBy`.
        clock.advance(5)
        assert clock.utc_now() > closed.idle_expires_at
        await service.check_output(slot.session_id, slot.owner_epoch, generation=slot.generation)
        clock.advance((closed.closing.close_by - clock.utc_now()).total_seconds())
        with pytest.raises(AdmissionError, match="session_expired"):
            await service.check_media(slot.session_id, slot.owner_epoch, generation=slot.generation)

    asyncio.run(scenario())


def test_only_the_second_voice_attempt_may_settle_an_open_one_as_unconfirmed():
    from tests.unit.test_conversation_slot import (
        UNCONFIRMED,
        at,
        attempt,
        authority_document,
        slot_document,
    )

    def state(number, settled, *, kind="live", session=None, **changes):
        progress = {
            "attempted": number,
            "settled": settled,
            "attempt": attempt(
                kind, number, attemptId=f"attempt-{number}", providerSessionId=session
            ),
            "settlementRef": f"{UNCONFIRMED}-{settled}" if settled else None,
        }
        document = {
            "attemptedThrough": number,
            "settledThrough": number - 1,
            "liveEverAttempted": kind == "live",
            "resources": {"model": {}, "capability": {}, "live": {}} | {kind: progress},
        }
        return authority_document([slot_document(**document | changes)])

    ended = {"phase": "ending", "terminalFence": True, "fencedAt": at(30), "generation": 2}
    assert transition(state(1, 0), state(2, 1))
    for name, before, after in (
        ("model", state(1, 0, kind="model"), state(2, 1, kind="model")),
        ("capability", state(1, 0, kind="capability"), state(2, 1, kind="capability")),
        ("third", state(2, 1), state(3, 2)),
        ("session", state(1, 0, session="provider-slot"), state(2, 1)),
        ("ended", state(1, 0, **ended), state(2, 1, **ended)),
        ("not settled", state(1, 0), state(2, 0)),
    ):
        assert not transition(before, after), name


def test_a_second_voice_attempt_is_recorded_only_in_place_of_the_named_first(admission_case):
    from caller_runtime.services.admission import AdmissionError

    service, repository, _container, clock, permit, _cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        slot = await service.reserve(permit(1, mode="speech"))

        async def record(kind="live", **options):
            return await service.begin_attempt(
                slot.session_id,
                slot.owner_epoch,
                kind=kind,
                binding_hash="e" * 64,
                generation=slot.generation,
                **options,
            )

        first = await record()
        other = first.model_copy(update={"attempt_id": "attempt-other"})
        for code, options in (
            ("work_busy", {}),
            ("stale_attempt", {"replaces": other}),
            ("stale_attempt", {"replaces": first, "kind": "model"}),
        ):
            with pytest.raises(AdmissionError, match=f"^{code}$"):
                await record(**options)
        second = await record(replaces=first)
        for replaces in (first, second):
            with pytest.raises(AdmissionError, match="^stale_attempt$"):
                await record(replaces=replaces)
        stored = (
            await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots[0]
        assert stored.resources["live"].attempt == second and stored.attempted_through == 2

    asyncio.run(scenario())


@pytest.fixture
def running(admission_case):
    """Calls that have begun, and a store whose next reads answer as the test says."""
    from types import SimpleNamespace

    from caller_runtime.domain.conversation import WorkBudget

    service, repository, container, clock, permit, _cache = admission_case
    stored = container.read_item
    calls = SimpleNamespace(
        service=service, container=container, clock=clock, reads=0, next=[], always=None
    )

    async def read_item(**options):
        calls.reads += 1
        answer = calls.next.pop(0) if calls.next else calls.always
        if answer is not None:
            await answer()
        return await stored(**options)

    async def begin(number=1, mode="speech"):
        if not container.records:
            await repository.initialize(
                now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
            )
        slot = await service.reserve(permit(number, actor=f"manager-{number}", mode=mode))
        return await service.mark_ready(slot.session_id, slot.owner_epoch)

    def media(slot, generation=1):
        return service.check_media(slot.session_id, slot.owner_epoch, generation=generation)

    def budget():
        return WorkBudget(clock.utc_now(), clock.utc_now() + timedelta(seconds=10))

    container.read_item = read_item
    for function in (begin, media, budget):
        setattr(calls, function.__name__, function)
    return calls


async def silent():
    await asyncio.Event().wait()


async def failed():
    raise RuntimeError("synthetic-private-store-detail")


def test_the_last_confirmed_state_counts_for_less_than_five_seconds(running):
    from caller_runtime.services.admission import AdmissionError

    async def scenario():
        slot = await running.begin()
        running.clock.advance(0.5)
        running.always, reads = silent, running.reads
        # The sound goes on while its read has no answer, and no second read starts meanwhile.
        for seconds in (0, 0.25, 0.25):
            running.clock.advance(seconds)
            assert await running.media(slot) == slot
            await asyncio.sleep(0)
            assert len(asyncio.all_tasks()) == 2 and running.reads == reads + 1
        await background()
        running.always = failed
        running.clock.advance(3.875)
        assert await running.media(slot) == slot
        await background()
        # Using the state doesn't make it newer.
        running.clock.advance(0.125)
        with pytest.raises(AdmissionError, match="^authority_unavailable$"):
            await running.media(slot)
        running.always = None
        assert await running.media(slot) == slot

    asyncio.run(scenario())


def test_a_call_that_the_runtime_has_stopped_is_refused_without_a_read(running):
    from caller_runtime.services.admission import AdmissionError

    async def scenario():
        slot = await running.begin()
        running.clock.advance(0.5)
        reads = running.reads
        running.service.fence_local(slot.session_id)
        with pytest.raises(AdmissionError, match="^terminal$"):
            await running.media(slot)
        with pytest.raises(AdmissionError, match="^terminal$"):
            await running.service.watch(
                slot.session_id, slot.owner_epoch, stopped=asyncio.Event(), observed=AsyncMock()
            )
        assert running.reads == reads

    asyncio.run(scenario())


@pytest.mark.parametrize("end", ["stop", "fence"])
def test_a_call_that_ends_during_its_first_bad_check_is_reported_once(running, end):
    from caller_runtime.services.admission import AdmissionError

    async def scenario():
        slot, stopped, reports = await running.begin(), asyncio.Event(), []
        running.service._check_report = lambda *report: reports.append(report)

        async def ends():
            if end == "stop":
                stopped.set()
            else:
                running.service.fence_local(slot.session_id)
            await silent()

        running.always = ends
        try:
            await running.service.watch(
                slot.session_id, slot.owner_epoch, stopped=stopped, observed=AsyncMock()
            )
        except AdmissionError as error:
            assert (end, error.code) == ("fence", "terminal")
        ((session, outcome, cause, seconds),) = reports
        assert (session, outcome, cause) == (slot.session_id, "ended", "state_slow")
        assert 0.8 <= seconds < 1.5

    asyncio.run(scenario())


@pytest.mark.parametrize("read", ["check", "perform"])
def test_a_failed_read_in_the_work_of_an_agent_is_repeated_for_five_seconds(running, read):
    from caller_runtime.services.admission import AdmissionError

    async def scenario():
        slot, loop = await running.begin(), asyncio.get_running_loop()
        work, sent = running.budget(), AsyncMock(return_value="sent")
        intent = await running.service.begin_attempt(
            slot.session_id,
            slot.owner_epoch,
            kind="model",
            binding_hash="e" * 64,
            generation=slot.generation,
            work=work,
        )

        async def act():
            if read == "perform":
                return await running.service.perform(intent, sent, work=work)
            return await running.service.check_work(
                slot.session_id, slot.owner_epoch, generation=slot.generation, work=work
            )

        running.always, started = failed, loop.time()
        with pytest.raises(AdmissionError, match="^authority_unavailable$"):
            await act()
        assert 4.5 <= loop.time() - started < 5.5
        assert not sent.called
        running.always, running.next, reads = None, [failed], running.reads
        await act()
        assert running.reads >= reads + 2
        assert sent.called == (read == "perform")

    asyncio.run(scenario())


def test_a_failed_read_at_the_start_of_a_call_is_not_repeated(running):
    from caller_runtime.services.admission import AdmissionError

    async def scenario():
        await running.begin(1)
        running.next, reads = [failed], running.reads
        with pytest.raises(AdmissionError, match="^authority_unavailable$"):
            await running.begin(2)
        assert running.reads == reads + 1

    asyncio.run(scenario())


def test_a_late_answer_of_an_older_read_does_not_replace_a_newer_own_write(running):
    async def scenario():
        slot = await running.begin()
        read, taken, answer = running.container.read_item, asyncio.Event(), asyncio.Event()

        async def late_answer(**options):
            running.container.read_item = read
            document = await read(**options)
            taken.set()
            await answer.wait()
            return document

        running.clock.advance(0.5)
        running.container.read_item = late_answer
        assert await running.media(slot) == slot
        await taken.wait()
        running.clock.advance(0.25)
        await running.service.retire_generation(
            slot.session_id, slot.owner_epoch, generation=1, work=running.budget()
        )
        answer.set()
        await background()
        running.always = failed
        assert (await running.media(slot, generation=2)).generation == 2

    asyncio.run(scenario())


def test_a_late_answer_of_an_older_read_does_not_bring_back_a_released_slot(running):
    from caller_runtime.services.admission import AdmissionError

    async def scenario():
        slot = await running.begin()
        read, taken, answer = running.container.read_item, asyncio.Event(), asyncio.Event()

        async def late_answer(**options):
            running.container.read_item = read
            document = await read(**options)
            taken.set()
            await answer.wait()
            return document

        running.clock.advance(0.5)
        running.container.read_item = late_answer
        older = asyncio.create_task(
            running.service.check_work(
                slot.session_id,
                slot.owner_epoch,
                generation=slot.generation,
                work=running.budget(),
            )
        )
        await taken.wait()
        running.container.records["browser-test-authority-v1"]["slots"] = []
        running.clock.advance(0.25)
        # This sound starts the newer read and doesn't wait for it.
        assert await running.media(slot) == slot
        await background(older)
        with pytest.raises(AdmissionError, match="^stale_owner$"):
            await running.media(slot)
        answer.set()
        # The work whose own read was late sees the newer state too.
        with pytest.raises(AdmissionError, match="^stale_owner$"):
            await older
        running.always = failed
        running.clock.advance(0.5)
        with pytest.raises(AdmissionError, match="^stale_owner$"):
            await running.media(slot)

    asyncio.run(scenario())


def changed_elsewhere(running, **changes):
    """Another copy stores a change of the first slot, or removes it."""
    record = running.container.records["browser-test-authority-v1"]
    if changes:
        record["slots"][0] |= changes
    else:
        del record["slots"][0]
    record["utcHighWater"] = running.clock.utc_now().isoformat()
    record["_etag"] = '"another-copy"'


@pytest.mark.parametrize("later", [0, 0.25], ids=["same-time", "later-time"])
def test_a_late_answer_of_an_own_write_does_not_hide_a_refusal(running, later):
    from caller_runtime.services.admission import AdmissionError

    async def scenario():
        slot = await running.begin()
        write, written, answer = running.container.replace_item, asyncio.Event(), asyncio.Event()

        async def late_answer(*arguments, **options):
            document = await write(*arguments, **options)
            written.set()
            await answer.wait()
            return document

        running.container.replace_item = late_answer
        own = asyncio.create_task(running.service.heartbeat())
        await written.wait()
        running.clock.advance(later)
        changed_elsewhere(running)
        running.clock.advance(0.5)
        await running.media(slot)
        await background(own)
        answer.set()
        assert await own
        running.always = failed
        with pytest.raises(AdmissionError, match="^stale_owner$"):
            await running.media(slot)

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({}, "stale_owner"),
        ({"ownerId": "another-owner"}, "stale_owner"),
        ({"ownerEpoch": 2}, "stale_owner"),
        ({"phase": "ending", "terminalFence": True, "generation": 2}, "terminal"),
    ],
    ids=["released", "owner", "epoch", "fenced"],
)
def test_sound_ends_with_the_check_after_the_read_that_shows_a_refusal(running, changes, code):
    from caller_runtime.services.admission import AdmissionError

    async def scenario():
        slot = await running.begin()
        running.clock.advance(0.5)
        fenced = {"fencedAt": running.clock.utc_now().isoformat()} if code == "terminal" else {}
        changed_elsewhere(running, **changes, **fenced)
        assert await running.media(slot) == slot
        await background()
        for check in (running.service.check_media, running.service.check_output):
            with pytest.raises(AdmissionError, match=f"^{code}$"):
                await check(slot.session_id, slot.owner_epoch, generation=1)

    asyncio.run(scenario())


def test_a_failed_read_next_to_the_sound_is_repeated_after_half_a_second(running):
    async def scenario():
        slot = await running.begin()
        running.clock.advance(0.5)
        running.always, reads = failed, running.reads
        for seconds, expected in ((0, 1), (0.25, 1), (0.25, 2), (0.25, 2), (0.25, 3)):
            running.clock.advance(seconds)
            for _ in range(5):
                assert await running.media(slot) == slot
            await background()
            assert running.reads == reads + expected

    asyncio.run(scenario())


def test_changes_of_one_copy_take_turns_and_start_from_the_known_state(running):
    async def scenario():
        slots = [await running.begin(number) for number in (1, 2, 3)]
        write, writing, most = running.container.replace_item, [], []

        async def slow_write(*arguments, **options):
            writing.append(True)
            most.append(len(writing))
            await asyncio.sleep(0.01)
            writing.pop()
            return await write(*arguments, **options)

        running.container.replace_item, reads = slow_write, running.reads

        def interrupt(slot):
            return running.service.retire_generation(
                slot.session_id, slot.owner_epoch, generation=1, work=running.budget()
            )

        changed = await asyncio.gather(*(interrupt(slot) for slot in slots))
        assert [slot.generation for slot in changed] == [2, 2, 2]
        assert (most, running.reads) == ([1, 1, 1], reads)
        # A change of another copy makes the next one start again, from a fresh read.
        changed_elsewhere(running, generation=5)
        running.container.replace_item = write
        again = await running.service.retire_generation(
            slots[1].session_id, slots[1].owner_epoch, generation=2, work=running.budget()
        )
        record = running.container.records["browser-test-authority-v1"]
        assert again.generation == 3 and running.reads == reads + 1
        assert [slot["generation"] for slot in record["slots"]] == [5, 3, 2]

    asyncio.run(scenario())


def test_waiting_for_the_turn_counts_toward_the_limit_of_a_change(running):
    from caller_runtime.domain.conversation import WorkBudget
    from caller_runtime.services.admission import AdmissionError

    async def scenario():
        slot, loop = await running.begin(), asyncio.get_running_loop()
        write, started = running.container.replace_item, asyncio.Event()

        async def no_answer(*_arguments, **_options):
            started.set()
            await silent()

        def interrupt():
            now = running.clock.utc_now()
            return running.service.retire_generation(
                slot.session_id,
                slot.owner_epoch,
                generation=1,
                work=WorkBudget(now, now + timedelta(seconds=0.25)),
            )

        running.container.replace_item = no_answer
        hanging = asyncio.create_task(running.service.heartbeat())
        await started.wait()
        begun = loop.time()
        with pytest.raises(AdmissionError, match="^authority_unavailable$"):
            await interrupt()
        assert 0.2 <= loop.time() - begun < 2
        hanging.cancel()
        await background()
        # The turn is free again, and nothing of the change that waited is stored.
        running.container.replace_item = write
        assert (await interrupt()).generation == 2

    asyncio.run(scenario())


def test_a_start_takes_the_place_that_another_copy_has_just_freed(running):
    async def scenario():
        for number in range(1, 6):
            await running.begin(number)
        changed_elsewhere(running)
        sixth = await running.begin(6)
        slots = running.container.records["browser-test-authority-v1"]["slots"]
        assert len(slots) == 5 and slots[-1]["sessionId"] == sixth.session_id

    asyncio.run(scenario())


def test_a_sweep_without_an_answer_gives_its_turn_back_after_one_limit(running, monkeypatch):
    from caller_runtime.services import admission

    async def scenario():
        slot, loop = await running.begin(), asyncio.get_running_loop()

        async def hanging_release(*_arguments, **_options):
            await silent()

        with monkeypatch.context() as patch:
            patch.setattr(admission, "candidates", lambda *_arguments, **_options: ["other"])
            patch.setattr(admission, "release", hanging_release)
            patch.setattr(running.service, "_deadline", lambda *_: loop.time() + 0.25)
            async with asyncio.timeout(3):
                with pytest.raises(admission.AdmissionError, match="^authority_unavailable$"):
                    await running.service.sweep()
        assert await running.service.heartbeat()
        assert await running.media(slot) == slot

    asyncio.run(scenario())


def words(running, slot, mode="speech"):
    return running.service.user_activity(slot.session_id, slot.owner_epoch, generation=1, mode=mode)


def count_writes(running, answer=None):
    """Counts the writes, which fail or hang as `answer` says."""
    write, writes = running.container.replace_item, []

    async def replace_item(*arguments, **options):
        writes.append(running.clock.utc_now())
        if answer is not None:
            await answer()
        return await write(*arguments, **options)

    running.container.replace_item = replace_item
    return writes


def stored_slot(running):
    return running.container.records["browser-test-authority-v1"]["slots"][0]


@pytest.mark.parametrize("mode", ["speech", "text"])
def test_words_that_cannot_be_stored_count_and_do_not_end_the_call(running, mode):
    from caller_runtime.services.admission import AdmissionError

    async def scenario():
        slot = await running.begin(mode=mode)
        running.clock.advance(slot.idle_seconds - 1)
        store = running.container.replace_item
        writes = count_writes(running, failed)
        for number in (1, 2, 3):
            running.clock.advance(0.25)
            heard = await words(running, slot, mode)
            await background()
            assert len(writes) == number and heard.last_user_at == running.clock.utc_now()
        running.container.replace_item = store
        last = running.clock.utc_now()
        # The stored limit is over, and the call goes on for the full time from the last words.
        running.clock.advance(slot.idle_seconds - 0.25)
        checked = await running.media(slot)
        assert stored_slot(running)["lastUserAt"] is None
        assert checked.idle_expires_at == last + timedelta(seconds=slot.idle_seconds)
        assert not running.service.expired(slot)
        await background()
        running.clock.advance(0.25)
        assert running.service.expired(slot)
        with pytest.raises(AdmissionError, match="^session_expired$"):
            await running.media(slot)
        with pytest.raises(AdmissionError, match="^session_expired$"):
            await words(running, slot, mode)

    asyncio.run(scenario())


@pytest.mark.parametrize("mode", ["speech", "text"])
def test_words_are_stored_every_two_seconds_and_never_wait(running, mode):
    async def scenario():
        slot = await running.begin(mode=mode)
        start, answer = running.clock.utc_now(), asyncio.Event()
        writes = count_writes(running, answer.wait)
        for _ in range(32):
            # The first write has no answer yet: `words` would hang here if it waited for it.
            async with asyncio.timeout(0.5):
                heard = await words(running, slot, mode)
            assert heard.last_user_at == running.clock.utc_now()
            if running.clock.utc_now() - start == timedelta(seconds=1):
                answer.set()
            await asyncio.sleep(0)
            if answer.is_set():
                await background()
            running.clock.advance(0.125)
        assert writes == [start, start + timedelta(seconds=2)]
        assert datetime.fromisoformat(stored_slot(running)["lastUserAt"]) == writes[1]

    asyncio.run(scenario())


def test_the_two_seconds_count_from_the_write_and_not_from_the_wait_for_its_turn(running):
    async def scenario():
        slot = await running.begin()
        start, writes = running.clock.utc_now(), count_writes(running)
        async with running.service._turn(asyncio.get_running_loop().time() + 5):
            await words(running, slot)
            for _ in range(5):
                await asyncio.sleep(0)
            assert writes == []
            running.clock.advance(0.75)
        await background()
        for _ in range(9):
            running.clock.advance(0.25)
            await words(running, slot)
            await background()
        assert writes == [start + timedelta(seconds=seconds) for seconds in (0.75, 2.75)]

    asyncio.run(scenario())


def test_words_at_the_very_start_are_stored(running):
    async def scenario():
        slot = await running.begin()
        assert (await words(running, slot)).last_user_at == slot.started_at
        await background()
        assert stored_slot(running)["lastUserAt"] is not None

    asyncio.run(scenario())


def test_another_change_stores_the_words_and_the_closing_freezes_them(running):
    from caller_runtime.domain.conversation import CLOSING_GRACE
    from caller_runtime.services.admission import AdmissionError

    async def scenario():
        slot = await running.begin()
        running.clock.advance(100)
        store = running.container.replace_item
        count_writes(running, failed)
        heard = await words(running, slot)
        await background()
        running.container.replace_item = store
        running.clock.advance(slot.idle_seconds - 1)
        closed = await running.service.begin_closing(
            slot.session_id, slot.owner_epoch, reason="inactivity"
        )
        assert closed.idle_expires_at == heard.idle_expires_at > slot.idle_expires_at
        assert closed.closing.close_by == heard.idle_expires_at + CLOSING_GRACE
        running.clock.advance(0.5)
        with pytest.raises(AdmissionError, match="^session_closing$"):
            await words(running, slot)
        await background()
        checked = await running.media(slot)
        assert (checked.last_user_at, checked.idle_expires_at) == (
            heard.last_user_at,
            heard.idle_expires_at,
        )
        ended = await running.service.mark_terminal(slot.session_id, slot.owner_epoch)
        assert ended.last_user_at == heard.last_user_at

    asyncio.run(scenario())


def test_a_refusal_that_the_write_of_the_words_finds_ends_the_call_with_the_next_check(running):
    from caller_runtime.services.admission import AdmissionError

    async def scenario():
        slot = await running.begin()
        changed_elsewhere(running)
        assert await words(running, slot)
        await background()
        reads = running.reads
        with pytest.raises(AdmissionError, match="^stale_owner$"):
            await running.media(slot)
        assert running.reads == reads

    asyncio.run(scenario())


@pytest.mark.parametrize("seconds", [550, 600], ids=["sign-in", "call"])
def test_words_do_not_move_the_limits_of_the_call_and_the_sign_in(running, seconds):
    from caller_runtime.services.admission import AdmissionError

    async def scenario():
        slot = await running.begin()
        ends = slot.started_at + timedelta(seconds=seconds)
        if seconds < 600:
            changed_elsewhere(running, authExpiresAt=ends.isoformat())
        for pause in (*[100] * 5, seconds - 500.5):
            running.clock.advance(pause)
            await words(running, slot)
            await background()
        running.clock.advance(0.5)
        with pytest.raises(AdmissionError, match="^session_expired$"):
            await words(running, slot)
        with pytest.raises(AdmissionError, match="^session_expired$"):
            await running.media(slot)

    asyncio.run(scenario())


def test_the_watch_keeps_a_call_whose_words_could_not_be_stored(running):
    async def scenario():
        slot, stopped, seen = await running.begin(), asyncio.Event(), []
        running.clock.advance(slot.idle_seconds - 1)
        count_writes(running, failed)
        heard = await words(running, slot)
        await background()
        # Past the stored limit: first a failed check with the known state, then a good one.
        running.clock.advance(1)
        running.next = [failed]

        async def observed(current):
            seen.append(current.idle_expires_at)
            stopped.set()

        await running.service.watch(
            slot.session_id, slot.owner_epoch, stopped=stopped, observed=observed
        )
        assert seen == [heard.idle_expires_at] and not running.next

    asyncio.run(scenario())


def test_a_first_read_that_fails_late_is_repeated_too(running, monkeypatch):
    from caller_runtime.services import admission

    monkeypatch.setattr(admission, "CONFIRMED_SECONDS", 0.5)

    async def failed_late():
        await asyncio.sleep(0.6)
        await failed()

    async def scenario():
        slot = await running.begin()
        running.next, reads = [failed_late], running.reads
        checked = await running.service.check_work(
            slot.session_id, slot.owner_epoch, generation=slot.generation, work=running.budget()
        )
        assert (checked, running.reads) == (slot, reads + 2)

    asyncio.run(scenario())
