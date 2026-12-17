"""Canonical WAV admission and create-only, verified private evaluation objects."""

import json
import struct
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Protocol

from azure.core.exceptions import ResourceNotFoundError
from azure.storage.blob.aio import ContainerClient
from fastapi.responses import StreamingResponse

from evaluation.datasets import CONTENT_FIELDS
from evaluation.observability import Telemetry
from evaluation.policy import Document, restricted
from evaluation.validation import Refusal, decode

HEADER = struct.Struct("<4sI8sIHHIIHH4sI")
BYTES_PER_SECOND = 48_000
MAX_PCM = 600 * BYTES_PER_SECOND
MAX_WAV = MAX_PCM + HEADER.size


def pcm(raw: bytes) -> bytes:
    size = len(raw) - HEADER.size
    if size > MAX_PCM:
        raise Refusal("audio_too_large", "audio", 413)
    if (
        size < 2
        or size % 2
        or HEADER.unpack_from(raw)
        != (
            b"RIFF",
            size + 36,
            b"WAVEfmt ",
            16,
            1,
            1,
            24_000,
            BYTES_PER_SECOND,
            2,
            16,
            b"data",
            size,
        )
    ):
        raise Refusal("invalid_audio", "audio")
    return raw[HEADER.size :]


class Blob(Protocol):
    async def exists(self, key: str) -> bool: ...
    async def create(self, key: str, data: bytes) -> None: ...
    async def protect(self, key: str) -> None: ...
    async def read(self, key: str) -> bytes: ...
    def chunks(self, key: str) -> AsyncIterator[bytes]: ...
    async def delete(self, key: str) -> None: ...


@dataclass
class AzureBlob:
    """Use the host's managed-identity container; never issue a storage URL."""

    container: ContainerClient

    async def create(self, key: str, data: bytes) -> None:
        await self.container.upload_blob(key, data, overwrite=False)

    async def protect(self, key: str) -> None:
        await self.container.get_blob_client(key).set_blob_tags({"classification": "real"})

    async def exists(self, key: str) -> bool:
        try:
            await self.container.get_blob_client(key).get_blob_properties()
        except ResourceNotFoundError as error:
            if getattr(error, "error_code", None) == "BlobNotFound":
                return False
            raise
        return True

    async def chunks(self, key: str) -> AsyncIterator[bytes]:
        try:
            download = await self.container.download_blob(key, offset=0, length=MAX_PCM + 1)
            async for chunk in download.chunks():
                yield chunk
        except ResourceNotFoundError as error:
            if getattr(error, "error_code", None) != "BlobNotFound":
                raise
            raise KeyError from None

    async def read(self, key: str) -> bytes:
        return b"".join([chunk async for chunk in self.chunks(key)])

    async def delete(self, key: str) -> None:
        try:
            await self.container.delete_blob(key)
        except ResourceNotFoundError as error:
            if getattr(error, "error_code", None) != "BlobNotFound":
                raise


async def stream(
    chunks: AsyncIterator[bytes], failure: Callable[[str], None], expected: int | None = None
) -> AsyncIterator[bytes]:
    total = 0
    try:
        async for chunk in chunks:
            total += len(chunk)
            if total > (expected or MAX_PCM):
                raise ValueError
            yield chunk
        if expected is not None and total != expected:
            raise ValueError
    except Exception:
        failure("blob")
        # The response may have started. Abort without appending a JSON error.
        raise RuntimeError("media_unavailable") from None


@dataclass
class Media:
    blob: Blob | None
    telemetry: Telemetry

    def storage(self) -> Blob:
        if self.blob is None:
            raise Refusal("dependency_unavailable", status=503)
        return self.blob

    async def read(self, key: str) -> bytes:
        try:
            return await self.storage().read(key)
        except Exception:
            self.telemetry.failure("blob")
            raise Refusal("dependency_unavailable", status=503) from None

    async def content(self, entry: Document) -> Document:
        if restricted(entry):
            raise Refusal("real_data_disabled", status=403)
        if ref := entry.get("textRef"):
            return decode(await self.read(ref))
        return {}

    async def promote(self, key: str, source: bytes | str) -> None:
        data = await self.read(source) if isinstance(source, str) else source
        try:
            storage = self.storage()
            await storage.create(key, data)
            if await storage.read(key) != data:
                raise ValueError
        except Exception:
            self.telemetry.failure("blob")
            raise Refusal("dependency_unavailable", status=503) from None

    async def erase(self, key: str) -> None:
        try:
            storage = self.storage()
            await storage.delete(key)
            if await storage.exists(key):
                raise ValueError
        except Exception:
            self.telemetry.failure("blob")
            raise TimeoutError("deletion_unverified") from None

    async def playback(self, entry: Document) -> StreamingResponse:
        if restricted(entry):
            raise Refusal("real_data_disabled", status=403)
        if "audioRef" not in entry:
            raise Refusal("not_found", status=404)
        expected = round(entry["duration"] * BYTES_PER_SECOND)
        chunks = self.storage().chunks(entry["audioRef"])
        try:
            first = await anext(chunks)
            if not first or len(first) > expected or not 0 < expected <= MAX_PCM:
                raise ValueError
        except Exception:
            self.telemetry.failure("blob")
            raise Refusal("dependency_unavailable", status=503) from None

        async def body() -> AsyncIterator[bytes]:
            yield first
            async for chunk in chunks:
                yield chunk

        return StreamingResponse(
            stream(body(), self.telemetry.failure, expected),
            media_type="application/octet-stream",
            headers={"Content-Length": str(expected)},
        )


def case_bytes(case: Document) -> bytes:
    erasable = {key: case[key] for key in CONTENT_FIELDS if key in case}
    return json.dumps(erasable, ensure_ascii=False, separators=(",", ":")).encode()
