"""Single-use, conditional writes to the environment's private recording container."""

import asyncio
from collections.abc import Awaitable
from typing import cast

from azure.core import MatchConditions
from azure.core.credentials_async import AsyncTokenCredential
from azure.core.exceptions import ResourceExistsError, ResourceModifiedError
from azure.storage.blob.aio import BlobClient, ContainerClient

from caller_runtime.domain.ports import CredentialPort
from caller_runtime.domain.recording import Recording


class StoreError(Exception):
    """Only a fixed telemetry reason crosses the adapter boundary."""


async def _write(operation: Awaitable[object], *, creating: bool = False) -> None:
    try:
        async with asyncio.timeout(2):
            await operation
    except TimeoutError:
        raise StoreError("storage_timeout") from None
    except ResourceExistsError, ResourceModifiedError:
        raise StoreError("collision" if creating else "storage_unavailable") from None
    except Exception:
        raise StoreError("storage_unavailable") from None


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
        await _write(self._blob.append_block(block, appendpos_condition=position))
        self._position = position + len(block)


class RecordingStore:
    def __init__(self, endpoint: str, credential: CredentialPort) -> None:
        self._container = ContainerClient(
            endpoint, "recordings", credential=cast(AsyncTokenCredential, credential), retry_total=0
        )

    async def create(self, item: Recording) -> Writer:
        blob = self._container.get_blob_client(item.path)
        await _write(
            blob.create_append_blob(
                metadata=item.metadata(), match_condition=MatchConditions.IfMissing
            ),
            creating=True,
        )
        return Writer(blob)

    async def close(self) -> None:
        await self._container.close()
