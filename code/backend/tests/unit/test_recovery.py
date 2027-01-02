"""The slot sweep (feature 008, R7) and the manual recovery command that shares its rules."""

import asyncio
from datetime import timedelta

import pytest
from azure.cosmos.exceptions import CosmosHttpResponseError

from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store


def replica(admission_case, owner_id):
    """Another runtime replica on the same authority, with its own owner id."""
    from caller_runtime.services.admission import TestAdmissionService

    service, repository, container, clock, permit, cache = admission_case
    return TestAdmissionService(
        repository=repository,
        configuration=cache,
        owner_id=owner_id,
        utc_now=clock.utc_now,
        monotonic=clock.monotonic,
        max_clock_skew_seconds=0,
    )


async def held(service, permit, clock, number, kind=None, *, bound=True, fence=True):
    """A slot of `service`, optionally with one open attempt of `kind`, optionally fenced."""
    from caller_runtime.domain.conversation import WorkBudget

    mode = "speech" if kind == "live" else "text"
    slot = await service.reserve(permit(number, actor=f"manager-{number}", mode=mode))
    slot = await service.mark_ready(slot.session_id, slot.owner_epoch)
    if kind is not None:
        now = clock.utc_now()
        work = WorkBudget(now, now + timedelta(seconds=10))
        intent = await service.begin_attempt(
            slot.session_id,
            slot.owner_epoch,
            kind=kind,
            binding_hash="a" * 64,
            generation=slot.generation,
            work=work,
        )
        if kind == "live" and bound:

            async def opened():
                return None

            await service.perform(intent, opened, work=work)
            await service.bind_live_session(intent, provider_session_id=f"provider-{number}")
    if fence:
        await service.mark_terminal(slot.session_id, slot.owner_epoch)
    return slot.session_id


async def read(repository):
    return (await repository.read(deadline=asyncio.get_running_loop().time() + 1)).authority


def test_a_release_step_settles_open_attempts_as_unconfirmed_behind_the_fence(admission_case):
    from caller_runtime.domain.configuration import encoded
    from caller_runtime.domain.conversation import TestSlot
    from caller_runtime.recovery import step

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        cases = {
            "model": await held(service, permit, clock, 1, "model"),
            "live": await held(service, permit, clock, 2, "live"),
            "unbound": await held(service, permit, clock, 3, "live", bound=False),
            "none": await held(service, permit, clock, 4),
        }
        slots = {slot.session_id: slot for slot in (await read(repository)).slots}
        now = clock.utc_now()
        expected = {
            "model": ("released_unconfirmed", ["model"]),
            "live": ("released_unconfirmed", ["live"]),
            "unbound": ("released_unconfirmed", ["live"]),
            "none": ("no_external_attempt", None),
        }
        for name, session_id in cases.items():
            document = step(slots[session_id], now)
            assert document is not None
            stepped = TestSlot.model_validate_json(encoded(document))
            assert stepped.phase == "cleanup_pending"
            evidence = stepped.cleanup_evidence
            assert evidence is not None
            assert (evidence.kind, evidence.unconfirmed) == expected[name], name
            for kind in ("model", "live"):
                progress = stepped.resources[kind]
                assert progress.settled == progress.attempted
                if progress.attempted:
                    assert progress.settlement_ref.startswith("released-unconfirmed-")
            assert stepped.closure_receipt is None
            # A slot that already carries evidence is ready for removal.
            assert step(stepped, now) is None

    asyncio.run(scenario())


def test_the_sweep_releases_slots_fenced_twenty_seconds_ago_on_any_replica(admission_case):
    service, repository, container, clock, permit, cache = admission_case
    sweeper = replica(admission_case, "runtime-owner-other")

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        fenced = [
            await held(service, permit, clock, 1, "model"),
            await held(service, permit, clock, 2, "live"),
            await held(service, permit, clock, 3, "live", bound=False),
            await held(service, permit, clock, 4),
        ]
        active = await held(service, permit, clock, 5, fence=False)
        clock.advance(19)
        await service.heartbeat()
        assert await sweeper.sweep() == []
        clock.advance(1)
        await service.heartbeat()
        released = await sweeper.sweep()
        assert sorted(item.session_id for item in released) == sorted(fenced)
        assert {item.by for item in released} == {"sweep_fenced"}
        assert {item.session_id: item.unconfirmed for item in released} == {
            fenced[0]: ("model",),
            fenced[1]: ("live",),
            fenced[2]: ("live",),
            fenced[3]: (),
        }
        assert all(clock.utc_now() - item.failed_at == timedelta(seconds=20) for item in released)
        # The owner is alive and its slot is not fenced: it is never touched (G5).
        assert [slot.session_id for slot in (await read(repository)).slots] == [active]
        # The released managers can start again; the limits are unchanged (G4).
        for number in (1, 2, 3, 4):
            slot = await service.reserve(permit(10 + number, actor=f"manager-{number}"))
            assert slot.owner_id == "runtime-owner-fixture"
        assert len((await read(repository)).slots) == 5

    asyncio.run(scenario())


@pytest.mark.parametrize("conflict", [False, True])
def test_each_step_of_a_release_starts_from_the_result_of_the_one_before(admission_case, conflict):
    service, repository, container, clock, permit, cache = admission_case
    sweeper = replica(admission_case, "runtime-owner-other")

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        orphan = await held(service, permit, clock, 1, "live", fence=False)
        clock.advance(20)
        stored, write, steps = container.read_item, container.replace_item, []

        async def read_item(**options):
            steps.append("read")
            return await stored(**options)

        async def replace_item(*arguments, **options):
            steps.append("write")
            if conflict and steps.count("write") == 2:
                raise CosmosHttpResponseError(status_code=412)
            return await write(*arguments, **options)

        container.read_item, container.replace_item = read_item, replace_item
        assert [item.session_id for item in await sweeper.sweep()] == [orphan]
        # The sweep looks for slots first, and the release reads once before it changes one.
        again = ["write", "read"] if conflict else []
        assert steps == ["read", "read", "write", *again, "write", "write"]

    asyncio.run(scenario())


def test_the_sweep_fences_and_releases_slots_of_an_owner_gone_twenty_seconds(admission_case):
    service, repository, container, clock, permit, cache = admission_case
    sweeper = replica(admission_case, "runtime-owner-other")

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        orphan = await held(service, permit, clock, 1, "live", fence=False)
        own = await held(sweeper, permit, clock, 2, fence=False)
        # Heartbeats every 10 s keep the owner alive for as long as it runs.
        for _ in range(3):
            clock.advance(10)
            assert await service.heartbeat()
            await sweeper.heartbeat()
            assert await sweeper.sweep() == []
        authority = await read(repository)
        assert set(authority.owners) == {"runtime-owner-fixture", "runtime-owner-other"}
        # The owner stops (a restart): 20 s after its last heartbeat its slot is released.
        clock.advance(19)
        await sweeper.heartbeat()
        assert await sweeper.sweep() == []
        clock.advance(1)
        await sweeper.heartbeat()
        released = await sweeper.sweep()
        assert [(item.session_id, item.by, item.unconfirmed) for item in released] == [
            (orphan, "sweep_owner", ("live",))
        ]
        # A sweeping replica never treats itself as gone.
        assert [slot.session_id for slot in (await read(repository)).slots] == [own]
        # The released session's late writes are refused as stale (G3).
        from caller_runtime.services.admission import AdmissionError

        with pytest.raises(AdmissionError, match="stale_owner"):
            await service.mark_terminal(orphan, 1)

    asyncio.run(scenario())


def test_the_sweep_leaves_a_slot_with_an_open_capability_attempt(admission_case):
    service, repository, container, clock, permit, cache = admission_case
    sweeper = replica(admission_case, "runtime-owner-other")

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        capability = await held(service, permit, clock, 1, "capability")
        clock.advance(60)
        await sweeper.heartbeat()
        assert await sweeper.sweep() == []
        assert [slot.session_id for slot in (await read(repository)).slots] == [capability]

    asyncio.run(scenario())


def test_manual_recovery_applies_the_sweep_rules_and_the_five_minute_rule(admission_case):
    from caller_runtime.recovery import release_stuck_slots

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        model = await held(service, permit, clock, 1, "model")
        live = await held(service, permit, clock, 2, "live", fence=False)
        # Fenced now and the owner seen now: nothing to recover.
        assert await release_stuck_slots(repository, now=clock.utc_now(), apply=True) == []
        clock.advance(20)
        before = await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        assert sorted(await release_stuck_slots(repository, now=clock.utc_now(), apply=False)) == (
            sorted([model, live])
        )
        assert (await repository.read(deadline=asyncio.get_running_loop().time() + 1)).etag == (
            before.etag
        )
        assert sorted(await release_stuck_slots(repository, now=clock.utc_now(), apply=True)) == (
            sorted([model, live])
        )
        assert (await read(repository)).slots == []
        assert await release_stuck_slots(repository, now=clock.utc_now(), apply=True) == []

    asyncio.run(scenario())


def test_the_store_drops_a_slot_without_evidence_only_for_recovery_of_an_unbound_live_attempt(
    admission_case,
):
    from caller_runtime.adapters.admission_repository import AuthorityConflict
    from caller_runtime.domain.configuration import encoded
    from caller_runtime.domain.conversation import TestAuthority

    service, repository, container, clock, permit, cache = admission_case

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        unbound = await held(service, permit, clock, 1, "live", bound=False)
        bound = await held(service, permit, clock, 2, "live")
        current = await repository.read(deadline=asyncio.get_running_loop().time() + 1)
        for target, released in (
            (unbound, frozenset()),
            (bound, frozenset({bound})),
        ):
            document = current.authority.model_dump(mode="json", by_alias=True)
            document["slots"] = [s for s in document["slots"] if s["sessionId"] != target]
            with pytest.raises(AuthorityConflict):
                await repository.replace(
                    current,
                    TestAuthority.model_validate_json(encoded(document)),
                    deadline=asyncio.get_running_loop().time() + 1,
                    released=released,
                )
        document = current.authority.model_dump(mode="json", by_alias=True)
        document["slots"] = [s for s in document["slots"] if s["sessionId"] != unbound]
        await repository.replace(
            current,
            TestAuthority.model_validate_json(encoded(document)),
            deadline=asyncio.get_running_loop().time() + 1,
            released=frozenset({unbound}),
        )
        assert [slot.session_id for slot in (await read(repository)).slots] == [bound]

    asyncio.run(scenario())
