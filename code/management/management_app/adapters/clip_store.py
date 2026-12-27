"""Private audio clips of dataset cases, each a blob that is written once and never changed.

Every fault becomes the fixed code `unavailable`, so no storage detail reaches a caller.
"""

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime

from azure.core.exceptions import ResourceNotFoundError
from azure.storage.blob import ContentSettings, StorageErrorCode
from azure.storage.blob.aio import ContainerClient

from management_app.metrics import ManagementMetrics
from management_app.models.evaluation import Clip, EvaluationRefused

CONTAINER = "evaluation"
PREFIX = "clips/"
READ_SECONDS = 2.0
# For a whole clip, and for the list of all clips.
LONG_SECONDS = 30.0


@dataclass(frozen=True, slots=True)
class StoredClip:
    clip: Clip
    stored_at: datetime
    size: int


class ClipStore:
    def __init__(self, container: ContainerClient) -> None:
        self._container = container
        self.metrics: ManagementMetrics | None = None

    async def _guarded[Result](
        self, operation: Callable[[], Awaitable[Result]], seconds: float = READ_SECONDS
    ) -> Result | None:
        """The result, or None if the blob doesn't exist."""
        try:
            async with asyncio.timeout(seconds):
                return await operation()
        except Exception as error:
            if (
                isinstance(error, ResourceNotFoundError)
                and getattr(error, "error_code", None) == StorageErrorCode.BLOB_NOT_FOUND
            ):
                return None
            if self.metrics is not None:
                with suppress(Exception):
                    self.metrics.dependency_failure("evaluation_store", "unavailable")
            raise EvaluationRefused("unavailable") from None

    async def put(self, clip: Clip, data: bytes) -> None:
        async def write() -> None:
            await self._container.get_blob_client(PREFIX + clip.id).upload_blob(
                data,
                overwrite=False,
                metadata={"durationms": str(clip.duration_ms), "digest": clip.digest},
                content_settings=ContentSettings(content_type="audio/wav"),
            )

        await self._guarded(write, LONG_SECONDS)

    async def find(self, clip_id: str) -> StoredClip | None:
        async def read() -> StoredClip:
            found = await self._container.get_blob_client(PREFIX + clip_id).get_blob_properties()
            clip = Clip(
                id=clip_id,
                duration_ms=int(found.metadata["durationms"]),
                digest=found.metadata["digest"],
            )
            return StoredClip(clip, found.creation_time, found.size)

        return await self._guarded(read)

    async def read(self, clip_id: str, offset: int, length: int) -> bytes | None:
        async def download() -> bytes:
            blob = self._container.get_blob_client(PREFIX + clip_id)
            reader = await blob.download_blob(offset=offset, length=length)
            return await reader.readall()

        return await self._guarded(download)

    async def older_than(self, limit: datetime) -> list[str]:
        """The ids of the clips that were stored before this time."""

        async def read() -> list[str]:
            return [
                blob.name.removeprefix(PREFIX)
                async for blob in self._container.list_blobs(name_starts_with=PREFIX)
                if blob.creation_time < limit
            ]

        return await self._guarded(read, LONG_SECONDS) or []

    async def delete(self, clip_id: str) -> None:
        await self._guarded(self._container.get_blob_client(PREFIX + clip_id).delete_blob)

    async def close(self) -> None:
        await self._container.close()
