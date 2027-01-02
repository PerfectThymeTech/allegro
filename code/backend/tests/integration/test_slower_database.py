"""Calls and their sound stay on time when the store answers a little slower (issue 762)."""

import asyncio
from datetime import timedelta

from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store

SLOWER_SECONDS = 0.1


def slowed(container):
    """Each answer of the store comes 0.1 seconds later."""
    read, write = container.read_item, container.replace_item

    async def read_item(**options):
        document = await read(**options)
        await asyncio.sleep(SLOWER_SECONDS)
        return document

    async def replace_item(*arguments, **options):
        await asyncio.sleep(SLOWER_SECONDS)
        return await write(*arguments, **options)

    container.read_item, container.replace_item = read_item, replace_item


def test_sound_never_waits_during_constant_writes(admission_case):
    from caller_runtime.domain.conversation import WorkBudget

    service, repository, container, clock, permit, _cache = admission_case

    async def begin(number):
        slot = await service.reserve(permit(number, actor=f"manager-{number}", mode="speech"))
        return await service.mark_ready(slot.session_id, slot.owner_epoch)

    async def write_all_the_time(slot):
        while True:
            work = WorkBudget(clock.utc_now(), clock.utc_now() + timedelta(seconds=10))
            intent = await service.begin_attempt(
                slot.session_id,
                slot.owner_epoch,
                kind="model",
                binding_hash="e" * 64,
                generation=slot.generation,
                work=work,
            )
            await service.settle_attempt(intent, settlement_ref=f"model-{intent.number}")

    async def scenario():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )
        speaking, working = await begin(1), await begin(2)
        slowed(container)
        writing = asyncio.create_task(write_all_the_time(working))
        waited = []
        for piece in range(60):
            check = service.check_output if piece % 2 else service.check_media
            checked = asyncio.create_task(
                check(speaking.session_id, speaking.owner_epoch, generation=speaking.generation)
            )
            # The store needs 0.1 seconds, so a piece that is done by now didn't wait for it.
            await asyncio.sleep(0)
            if not checked.done():
                waited.append(piece)
            await checked
            await asyncio.sleep(1 / 64)
            clock.advance(1 / 64)
        assert not writing.done()
        writing.cancel()
        assert waited == [], "pieces of sound waited for the store"

    asyncio.run(scenario())
