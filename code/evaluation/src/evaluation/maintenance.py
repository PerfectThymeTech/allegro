"""Wake the primary retention pass on startup, changes and approaching deadlines."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from evaluation.retention import purge
from evaluation.store import Store


class Maintenance:
    def __init__(self, store: Store):
        self.store = store
        self.retention = asyncio.Event()

    def wake(self) -> None:
        self.retention.set()

    async def _loop(self) -> None:
        while True:
            self.retention.clear()
            try:
                delay = await purge(self.store)
            except Exception:
                self.store.telemetry.failure("store")
                delay = 60.0
            try:
                await asyncio.wait_for(self.retention.wait(), max(0.1, delay))
            except TimeoutError:
                pass

    @asynccontextmanager
    async def running(self) -> AsyncIterator[None]:
        task = asyncio.create_task(self._loop())
        try:
            yield
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
