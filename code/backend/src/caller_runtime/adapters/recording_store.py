"""Single-use, conditional writes to the environment's private recording container."""

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import suppress
from typing import cast

from azure.core import MatchConditions
from azure.core.credentials_async import AsyncTokenCredential
from azure.core.exceptions import (
    HttpResponseError,
    ResourceExistsError,
    ResourceModifiedError,
    ServiceRequestError,
    ServiceResponseError,
)
from azure.storage.blob import StorageErrorCode
from azure.storage.blob.aio import BlobClient, ContainerClient

from caller_runtime.domain.ports import CredentialPort
from caller_runtime.domain.recording import Recording
from caller_runtime.observability import Telemetry

ATTEMPT_SECONDS = 2
PAUSE_SECONDS = 1
FAULT_SECONDS = 30  # from the first failed attempt to the end of the last one
PASSING_STATUS = {408, 429, 500, 502, 503, 504}


class StoreError(Exception):
    """Only a fixed telemetry reason crosses the adapter boundary."""


async def _write(
    request: Callable[[], Awaitable[object]],
    recovered: Callable[[str, int], None],
    *,
    creating: bool = False,
) -> None:
    """Repeat a write until it is stored, a fault doesn't pass, or its time is over.

    Each attempt has the same condition, so storage refuses a second copy of a write that
    arrived without an answer. `recovered` gets the last reason and the milliseconds of a
    fault that passed.
    """
    loop = asyncio.get_running_loop()
    deadline = reason = None
    while True:
        end = loop.time() + ATTEMPT_SECONDS
        try:
            async with asyncio.timeout_at(end if deadline is None else min(end, deadline)):
                await request()
            break
        except TimeoutError:
            reason = "storage_timeout"
        except ServiceRequestError, ServiceResponseError:
            reason = "storage_unavailable"
        except HttpResponseError as error:
            if creating:
                stored = isinstance(error, (ResourceExistsError, ResourceModifiedError))
                if stored and deadline is None:
                    raise StoreError("collision") from None
            else:
                stored = (
                    getattr(error, "error_code", None)
                    == StorageErrorCode.APPEND_POSITION_CONDITION_NOT_MET
                )
            if stored:
                break  # The ID is random and only this writer appends: an attempt arrived.
            if error.status_code not in PASSING_STATUS:
                raise StoreError("storage_unavailable") from None
            reason = "storage_unavailable"
        except asyncio.CancelledError:
            if reason is None:
                raise
            raise StoreError(reason) from None
        except Exception:
            raise StoreError("storage_unavailable") from None
        if deadline is None:
            deadline = loop.time() + FAULT_SECONDS
        if loop.time() + PAUSE_SECONDS >= deadline:
            raise StoreError(reason)
        try:
            await asyncio.sleep(PAUSE_SECONDS)
        except asyncio.CancelledError:
            raise StoreError(reason) from None
    if deadline is not None and reason is not None:
        recovered(reason, int((loop.time() - deadline + FAULT_SECONDS) * 1000))


class Writer:
    def __init__(self, blob: BlobClient, recovered: Callable[[str, int], None]) -> None:
        self._blob, self._recovered = blob, recovered
        self._position: int | None = 0

    async def append(self, block: bytes) -> None:
        position = self._position
        if position is None or not 0 < len(block) < 1024**2:
            raise StoreError("storage_unavailable")
        # Until acknowledged, even cancellation leaves the next position unknown.
        self._position = None
        await _write(
            lambda: self._blob.append_block(block, appendpos_condition=position), self._recovered
        )
        self._position = position + len(block)


class RecordingStore:
    def __init__(self, endpoint: str, credential: CredentialPort, telemetry: Telemetry) -> None:
        self._telemetry = telemetry
        self._container = ContainerClient(
            endpoint, "recordings", credential=cast(AsyncTokenCredential, credential), retry_total=0
        )

    async def create(self, item: Recording) -> Writer:
        def recovered(reason: str, duration_ms: int) -> None:
            with suppress(Exception):
                self._telemetry.event(
                    "recording.recovered",
                    "success",
                    reason=reason,
                    fields={"recording_id": item.id, "duration_ms": duration_ms},
                )

        blob = self._container.get_blob_client(item.path)
        await _write(
            lambda: blob.create_append_blob(
                metadata=item.metadata(), match_condition=MatchConditions.IfMissing
            ),
            recovered,
            creating=True,
        )
        return Writer(blob, recovered)

    async def close(self) -> None:
        await self._container.close()
