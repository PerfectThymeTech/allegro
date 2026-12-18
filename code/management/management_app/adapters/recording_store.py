"""Read private v1 append blobs by validated locator, pinning every slice to one ETag."""

import asyncio
import json
import re
import struct
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal, Self

from azure.core import MatchConditions
from azure.core.credentials_async import AsyncTokenCredential
from azure.core.exceptions import (
    HttpResponseError,
    ResourceModifiedError,
    ResourceNotFoundError,
    ServiceRequestError,
    ServiceResponseError,
)
from azure.storage.blob import StorageErrorCode
from azure.storage.blob.aio import ContainerClient
from pydantic import Field, model_validator

from management_app.models.recording import RECORDING, RUN, RecordingId, RunId
from management_app.models.test_session import AwareTime, Digest, Identifier, TestMetadata

TAIL = 8200
WINDOW = 120_000
PART_LIMIT = 256 * 1024
MAX_BLOCK = 4 + 3 * PART_LIMIT
TRACK_LIMIT = 28 * 1024**2
MAX_SIZE = 2 * TRACK_LIMIT + 120 * (4 + PART_LIMIT + TAIL) + TAIL


class StoreUnavailable(RuntimeError):
    pass


class StoreTimeout(StoreUnavailable):
    pass


class CorruptRecording(StoreUnavailable):
    pass


class ScopeMismatch(StoreUnavailable):
    pass


class VersionConflict(StoreUnavailable):
    pass


class BlobMissing(StoreUnavailable):
    """The individual blob, not its container, was confirmed absent."""


def _confirm_absence(error: ResourceNotFoundError) -> None:
    if (
        error.status_code != 404
        or getattr(error, "error_code", None) != StorageErrorCode.BLOB_NOT_FOUND
    ):
        raise StoreUnavailable from None


def _path(identifier: str) -> str:
    if not RECORDING.fullmatch(identifier):
        raise ValueError("invalid_locator")
    prefix = "test" if identifier.startswith("t_") else f"run/{identifier[2:34]}"
    return f"v1/{prefix}/{identifier[-32:]}"


class Location(TestMetadata):
    id: RecordingId
    source: Literal["test_lab", "simulated_caller", "quality_run"]
    environment: Literal["int", "dev", "tst", "prd"]
    run_id: RunId | None
    owner_key: Digest
    conversation_id: Identifier
    leg: Literal[1]
    revision_id: Identifier
    revision_number: int = Field(ge=1, le=2**63 - 1)
    started_at: AwareTime
    size: int = Field(ge=0, le=MAX_SIZE)
    etag: str = Field(min_length=1, max_length=256, pattern=r"^[!-~]+$")

    @model_validator(mode="after")
    def scope(self) -> Self:
        prefix = f"r_{self.run_id}_" if self.run_id else "t_"
        if (
            self.etag == "*"
            or (self.source == "test_lab") != (self.run_id is None)
            or not self.id.startswith(prefix)
        ):
            raise ValueError("invalid_scope")
        return self


def _metadata(data: dict[str, str], size: int, etag: str) -> Location:
    if sum(len(k.encode("ascii")) + len(v.encode("ascii")) for k, v in data.items()) > 4096:
        raise ValueError("invalid_metadata")
    fields = {k.lower(): v for k, v in data.items()}
    if len(fields) != len(data) or fields.pop("version") != "1" or fields.pop("leg") != "1":
        raise ValueError("invalid_metadata")
    revision = fields.pop("revisionnumber")
    started = fields.pop("startedat")
    if not re.fullmatch(r"[1-9][0-9]{0,18}", revision) or not re.fullmatch(
        r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z", started
    ):
        raise ValueError("invalid_metadata")
    location = Location.model_validate(
        {
            "id": fields.pop("id"),
            "environment": fields.pop("environment"),
            "owner_key": fields.pop("ownerkey"),
            "conversation_id": fields.pop("conversationid"),
            "source": fields.pop("source"),
            "run_id": fields.pop("runid", None),
            "leg": 1,
            "revision_id": fields.pop("revisionid"),
            "revision_number": int(revision),
            "started_at": datetime.fromisoformat(started),
            "size": size,
            "etag": etag,
        }
    )
    if fields:
        raise ValueError("invalid_metadata")
    return location


@dataclass(frozen=True, slots=True)
class Page:
    items: list[Location]
    cursor: str | None
    invalid: bool


@dataclass(frozen=True, slots=True)
class Media:
    location: Location
    state: str
    samples: int
    caller_bytes: int
    assistant_bytes: int
    windows: tuple[tuple[int, int], ...]


def unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise CorruptRecording
    return result


def _index(location: Location, tail: bytes, now: datetime) -> Media:
    state, samples, caller, assistant = "open", 0, 0, 0
    windows: list[tuple[int, int]] = []
    if tail:
        length, magic = struct.unpack("<I4s", tail[-8:])
        if magic != b"REC1" or not 0 < length <= len(tail) - 8:
            raise CorruptRecording
        data = json.loads(tail[-8 - length : -8].decode(), object_pairs_hook=unique_fields)
        if not isinstance(data, dict) or set(data) != {
            "state",
            "samples",
            "callerBytes",
            "assistantBytes",
            "windows",
        }:
            raise CorruptRecording
        state, samples = data["state"], data["samples"]
        caller, assistant = data["callerBytes"], data["assistantBytes"]
        entries = data["windows"]
        if (
            state not in {"open", "complete", "incomplete", "failed"}
            or type(samples) is not int
            or not 0 <= samples <= 120 * WINDOW
            or not isinstance(entries, list)
            or len(entries) != (samples + WINDOW - 1) // WINDOW
            or any(
                type(n) is not int
                or not len(entries) <= n <= min(TRACK_LIMIT, len(entries) * PART_LIMIT)
                for n in (caller, assistant)
            )
            or not samples
            and state not in {"open", "failed"}
            or state == "complete"
            and (samples == 120 * WINDOW or TRACK_LIMIT in (caller, assistant))
        ):
            raise CorruptRecording
        end = total = 0
        for entry in entries:
            if (
                not isinstance(entry, list)
                or len(entry) != 2
                or any(type(n) is not int for n in entry)
            ):
                raise CorruptRecording
            start, stop = entry
            if (
                not (8 < start - end <= TAIL if windows else start == 0)
                or not 4 < stop - start <= MAX_BLOCK
            ):
                raise CorruptRecording
            windows.append((start, stop))
            end, total = stop, total + stop - start
        gap = location.size - length - 8 - end
        headers = total - caller - assistant
        if not (5 * len(entries) <= headers <= (4 + PART_LIMIT) * len(entries)) or (
            not 8 < gap <= TAIL if windows and state != "open" else gap != 0
        ):
            raise CorruptRecording
    if state == "open" and now - location.started_at > timedelta(seconds=615):
        state = "incomplete" if samples else "failed"
    return Media(location, state, samples, caller, assistant, tuple(windows))


async def _read[T](operation: Callable[[], Awaitable[T]]) -> T:
    for attempt in range(2):
        try:
            async with asyncio.timeout(2):
                return await operation()
        except ResourceNotFoundError, ScopeMismatch:
            raise
        except HttpResponseError as error:
            if isinstance(error, ResourceModifiedError) or error.status_code == 412:
                raise VersionConflict from None
            if attempt and error.status_code in {408, 504}:
                raise StoreTimeout from None
            if error.status_code not in {408, 429, 500, 502, 503, 504}:
                break
        except TimeoutError:
            if attempt:
                raise StoreTimeout from None
        except ServiceRequestError, ServiceResponseError:
            continue
        except Exception:
            break
    raise StoreUnavailable


class RecordingStore:
    def __init__(self, endpoint: str, credential: AsyncTokenCredential, environment: str) -> None:
        self.environment = environment
        self._container = ContainerClient(
            endpoint, "recordings", credential=credential, retry_total=0
        )

    async def locate(self, identifier: str, *, strict: bool = False) -> Location | None:
        if not RECORDING.fullmatch(identifier):
            return None
        blob = self._container.get_blob_client(_path(identifier))
        try:
            props = await _read(blob.get_blob_properties)
            item = _metadata(props.metadata, props.size, props.etag)
        except ResourceNotFoundError as error:
            _confirm_absence(error)
            return None
        except ValueError, KeyError, TypeError, AttributeError:
            if strict:
                raise ScopeMismatch from None
            return None
        if item.id == identifier and item.environment == self.environment:
            return item
        if strict:
            raise ScopeMismatch
        return None

    async def page(self, run_id: str | None, cursor: str | None) -> Page:
        if run_id is not None and not RUN.fullmatch(run_id):
            raise ScopeMismatch
        prefix = f"v1/run/{run_id}/" if run_id else "v1/"
        limit = 1 if run_id else 256

        async def listing() -> Page:
            pages = self._container.list_blobs(
                name_starts_with=prefix, results_per_page=limit, include=["metadata"]
            ).by_page(continuation_token=cursor)
            entries: list[Location] = []
            invalid = False
            count = 0
            async for entry in await anext(pages):
                count += 1
                if count > limit:
                    raise StoreUnavailable
                try:
                    item = _metadata(entry.metadata, entry.size, entry.etag)
                    if (
                        item.environment != self.environment
                        or not entry.name.startswith(prefix)
                        or entry.name != _path(item.id)
                    ):
                        raise ValueError
                except ValueError, KeyError, TypeError, AttributeError:
                    if run_id:
                        raise ScopeMismatch from None
                    # A malformed object must not block expiry of unrelated recordings.
                    invalid = True
                    continue
                entries.append(item)
            if not hasattr(pages, "continuation_token"):
                raise StoreUnavailable
            token = pages.continuation_token or None
            if token and (len(token) > 4096 or token == cursor or not count):
                raise StoreUnavailable
            return Page(entries, token, invalid)

        try:
            return await _read(listing)
        except ResourceNotFoundError:
            raise StoreUnavailable from None

    async def erase(self, item: Location) -> bool:
        """Confirm absence after ambiguous replies; never repeat an unconditional mutation."""
        if item.environment != self.environment:
            raise ScopeMismatch
        blob = self._container.get_blob_client(_path(item.id))
        timed_out = False
        try:
            async with asyncio.timeout(2):
                await blob.delete_blob(
                    etag=item.etag, match_condition=MatchConditions.IfNotModified
                )
            return True
        except ResourceNotFoundError as error:
            _confirm_absence(error)
            return True
        except ResourceModifiedError:
            raise VersionConflict from None
        except HttpResponseError as error:
            if error.status_code == 412:
                raise VersionConflict from None
            if error.status_code not in {408, 429, 500, 502, 503, 504}:
                raise StoreUnavailable from None
            timed_out = error.status_code in {408, 504}
        except TimeoutError:
            timed_out = True
        except ServiceRequestError, ServiceResponseError:
            pass
        current = await self.locate(item.id, strict=True)
        if current is None:
            return True
        if current.etag != item.etag:
            raise VersionConflict
        if not timed_out:
            raise StoreUnavailable
        return False

    async def first(self, run_id: str) -> Location | None:
        if not RUN.fullmatch(run_id):
            return None
        prefix = f"v1/run/{run_id}/"

        async def first_name() -> str | None:
            blobs = self._container.list_blobs(name_starts_with=prefix, results_per_page=1)
            entry = await anext(aiter(blobs), None)
            return entry.name if entry is not None else None

        try:
            name = await _read(first_name)
        except ResourceNotFoundError:
            raise StoreUnavailable from None
        if name is None or not name.startswith(prefix) or not RUN.fullmatch(name[len(prefix) :]):
            return None
        return await self.locate(f"r_{run_id}_{name[len(prefix) :]}")

    async def _slice(self, location: Location, offset: int, length: int) -> bytes:
        if not 0 < length <= MAX_BLOCK or not 0 <= offset <= location.size - length:
            raise CorruptRecording
        blob = self._container.get_blob_client(_path(location.id))

        async def download() -> bytes:
            reader = await blob.download_blob(
                offset=offset,
                length=length,
                etag=location.etag,
                match_condition=MatchConditions.IfNotModified,
            )
            return await reader.readall()

        try:
            data = await _read(download)
        except ResourceNotFoundError as error:
            _confirm_absence(error)
            raise BlobMissing from None
        if len(data) != length:
            raise CorruptRecording
        return data

    async def open(self, location: Location, now: datetime) -> Media:
        size = min(location.size, TAIL)
        tail = await self._slice(location, location.size - size, size) if size else b""
        try:
            return _index(location, tail, now)
        except ValueError, TypeError, RecursionError, struct.error:
            raise CorruptRecording from None

    async def read_header(self, media: Media, number: int) -> bytes:
        """Fetch the paired descriptors without downloading either compressed track."""
        if not 0 <= number < len(media.windows):
            raise ValueError("invalid_window")
        start, end = media.windows[number]
        prefix = await self._slice(media.location, start, 4)
        size = int.from_bytes(prefix, "little")
        # Leave at least one byte for each compressed track.
        if not 0 < size <= PART_LIMIT or start + 4 + size + 2 > end:
            raise CorruptRecording
        return await self._slice(media.location, start + 4, size)

    async def read_window(self, media: Media, number: int) -> bytes:
        if not 0 <= number < len(media.windows):
            raise ValueError("invalid_window")
        start, end = media.windows[number]
        return await self._slice(media.location, start, end - start)

    async def close(self) -> None:
        await self._container.close()
