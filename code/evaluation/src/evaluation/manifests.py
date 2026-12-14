"""Immutable case metadata chunks and the private objects staged for one publication."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime
from uuid import uuid4

from evaluation.audit import Documents
from evaluation.datasets import (
    STRUCTURED_FIELDS,
    Catalogue,
    origin_of,
    require_active,
    require_policy,
    validate_case,
    verify_content,
)
from evaluation.media import BYTES_PER_SECOND, Media, case_bytes
from evaluation.policy import Document
from evaluation.validation import Refusal

CHUNK_SIZE = 100
REFS = ("textRef", "audioRef")
type Entries = dict[str, Document]


def references(entries: Entries) -> set[str]:
    return {entry[key] for entry in entries.values() for key in REFS if key in entry}


def fields(entry: Document) -> Document:
    return {key: entry[key] for key in STRUCTURED_FIELDS if key in entry}


def summary(case_id: str, entry: Document) -> Document:
    result: Document = {
        "id": case_id,
        "status": "active",
        "scenarioTag": entry["scenarioTag"],
        "channel": entry["channel"],
    }
    if "duration" in entry:
        result["duration"] = entry["duration"]
    return result


@dataclass
class Manifest:
    asset: str
    scope: str
    publication: str = field(default_factory=lambda: uuid4().hex)
    entries: Entries = field(default_factory=dict)
    transfers: dict[str, bytes | str] = field(default_factory=dict)

    def put(self, case_id: str, key: str, source: str | bytes) -> None:
        prefix = f"{self.asset}/{self.scope}/{case_id}/{self.publication}"
        path = prefix if key == "audioRef" else prefix + ".json"
        self.entries[case_id][key] = path
        self.transfers[path] = source

    def copy(self, case_id: str, entry: Document) -> None:
        self.entries[case_id] = entry.copy()
        self.entries[case_id].pop("binding", None)
        for key in REFS:
            if key in entry:
                self.put(case_id, key, entry[key])

    def edit(
        self,
        case_id: str,
        changes: Document | bytes,
        now: str,
        catalogue: Catalogue,
        *,
        partial: bool,
    ) -> None:
        entry = self.entries[case_id]
        if "binding" in entry:
            verify_content(entry["binding"], changes, now)
        if isinstance(changes, bytes):
            validate_case(fields(entry), catalogue, partial=True, audio=True)
            self.put(case_id, "audioRef", changes)
            entry["duration"] = len(changes) / BYTES_PER_SECOND
        else:
            validate_case(changes, catalogue, partial=partial, audio="audioRef" in entry)
            for name in STRUCTURED_FIELDS:
                entry.pop(name, None)
            entry.update(fields(changes))
            self.put(case_id, "textRef", case_bytes(changes))
        entry.setdefault("firstStoredAt", now)

    async def write(self, records: Documents, bucket: str) -> None:
        items = list(self.entries.items())
        for offset in range(0, len(items), CHUNK_SIZE):
            chunk = items[offset : offset + CHUNK_SIZE]
            key = f"cases:{offset}"
            await records.commit(bucket, {key: (None, {"entries": chunk})})
            if list((await read_chunk(records, bucket, offset)).items()) != chunk:
                raise Refusal("dependency_unavailable", status=503)


async def read_chunk(records: Documents, bucket: str, offset: int) -> Entries:
    for delay in (0, 0.01, 0.02):
        if delay:
            await asyncio.sleep(delay)
        try:
            return dict((await records.read(bucket, f"cases:{offset}"))["entries"])
        except KeyError:
            continue
    raise Refusal("dependency_unavailable", status=503)


async def read_entries(records: Documents, bucket: str, count: int) -> Entries:
    entries: Entries = {}
    for offset in range(0, count, CHUNK_SIZE):
        entries.update(await read_chunk(records, bucket, offset))
    if len(entries) != count:
        raise Refusal("dependency_unavailable", status=503)
    return entries


def member(entries: Entries, case_id: str) -> Document:
    if case_id not in entries:
        raise Refusal("not_found", status=404)
    return entries[case_id]


async def validate_entry(
    entry: Document, media: Media, catalogue: Catalogue, policy: str, *, partial: bool = False
) -> None:
    require_policy(entry, policy)
    case = {**fields(entry), **await media.content(entry)}
    validate_case(case, catalogue, partial=partial, audio="audioRef" in entry)


async def publication_manifest(
    manifest: Manifest,
    cases: list[Document | str],
    base: Entries,
    staged: Entries,
    resolve: Callable[[Document], Awaitable[Document]],
    media: Media,
    catalogue: Catalogue,
    policy: str,
    now: str,
) -> None:
    for index, item in enumerate(cases):
        try:
            if isinstance(item, str) or "id" in item:
                case_id = item if isinstance(item, str) else item["id"]
                entry = staged[case_id] if case_id in staged else member(base, case_id)
                require_active(entry, policy == "real", datetime.fromisoformat(now))
                await validate_entry(entry, media, catalogue, policy)
                if case_id in staged:
                    manifest.copy(case_id, entry)
                else:
                    manifest.entries[case_id] = entry
                continue
            origin = origin_of(item.get("origin"))
            case_id = uuid4().hex
            if origin["kind"] == "pinned_case_copy":
                if set(item) != {"origin"}:
                    raise Refusal("unverified_origin", "origin")
                entry = await resolve(origin)
                await validate_entry(entry, media, catalogue, policy)
                manifest.copy(case_id, entry)
            else:
                case = {key: value for key, value in item.items() if key != "origin"}
                entry = (
                    await resolve(origin) if origin["kind"] == "trusted_source_reference" else {}
                )
                require_policy(entry, policy)
                manifest.entries[case_id] = entry
                manifest.edit(case_id, case, now, catalogue, partial=False)
                entry.pop("binding", None)
        except Refusal as error:
            if error.status != 422:
                raise
            path = f"cases[{index}]" + ("." + error.path if error.path else "")
            raise Refusal(error.code, path) from None
