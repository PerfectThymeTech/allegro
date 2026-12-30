"""Single-use, conditional writes to the environment's private recording container."""

import asyncio
from collections.abc import Awaitable, Callable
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

ATTEMPT_SECONDS = 2
PAUSE_SECONDS = 1
FAULT_SECONDS = 30  # from the first failed attempt to the end of the last one
PASSING_STATUS = {408, 429, 500, 502, 503, 504}


class StoreError(Exception):
    """Only a fixed telemetry reason crosses the adapter boundary."""


async def _write(request: Callable[[], Awaitable[object]], *, creating: bool = False) -> None:
    """Repeat a write until it is stored, a fault doesn't pass, or its time is over.

    Each attempt has the same condition, so storage refuses a second copy of a write that
    arrived without an answer.
    """
    loop = asyncio.get_running_loop()
    deadline = reason = None
    while True:
        end = loop.time() + ATTEMPT_SECONDS
        try:
            async with asyncio.timeout_at(end if deadline is None else min(end, deadline)):
                await request()
            return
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
                return  # The ID is random and only this writer appends: an attempt arrived.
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


class Writer:
    def __init__(self, blob: BlobClient) -> None:
        self._blob = blob
        self._position: int | None = 0

    async def append(self, block: bytes) -> None:
        position = self._position
        if position is None or not 0 < len(block) < 1024**2:
            raise StoreError("storage_unavailable")
        # Until acknowledged, even cancellation leaves the next position unknown.
        self._position = None
        await _write(lambda: self._blob.append_block(block, appendpos_condition=position))
        self._position = position + len(block)


class RecordingStore:
    def __init__(self, endpoint: str, credential: CredentialPort) -> None:
        self._container = ContainerClient(
            endpoint, "recordings", credential=cast(AsyncTokenCredential, credential), retry_total=0
        )

    async def create(self, item: Recording) -> Writer:
        blob = self._container.get_blob_client(item.path)
        await _write(
            lambda: blob.create_append_blob(
                metadata=item.metadata(), match_condition=MatchConditions.IfMissing
            ),
            creating=True,
        )
        return Writer(blob)

    async def close(self) -> None:
        await self._container.close()
