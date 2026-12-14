"""Publish staged evaluation records through one conditional organization transaction."""

import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from hashlib import sha256
from typing import Any
from uuid import uuid4

from azure.cosmos.aio import ContainerProxy
from azure.cosmos.exceptions import (
    CosmosBatchOperationError,
    CosmosHttpResponseError,
    CosmosResourceNotFoundError,
)

from evaluation.audit import Action, Documents, Journal, Sink
from evaluation.callers import judge_fences, review_state
from evaluation.observability import Signal, Telemetry
from evaluation.policy import Actor, Batch, Clock, Document, authorize
from evaluation.settings import Settings
from evaluation.validation import Refusal

LIMITS = {"callers": 200, "judges": 50, "datasets": 100}


@dataclass
class CosmosDocuments:
    """Adapter for evaluation-control (organizationId) or evaluation-records (bucket)."""

    container: ContainerProxy
    partition_field: str

    async def read(self, partition: str, key: str) -> Document:
        try:
            return dict(await self.container.read_item(key, partition_key=partition))
        except CosmosResourceNotFoundError:
            raise KeyError from None

    async def commit(self, partition: str, writes: Batch) -> None:
        operations: list[tuple[str, tuple[Any, ...], Document]] = []
        for key, (etag, value) in writes.items():
            body = {k: v for k, v in value.items() if not k.startswith("_")}
            body.update({"id": key, self.partition_field: partition})
            if etag is None:
                operations.append(("create", (body,), {}))
            else:
                operations.append(("replace", (key, body), {"if_match_etag": etag}))
        try:
            await self.container.execute_item_batch(operations, partition_key=partition)
        except (CosmosBatchOperationError, CosmosHttpResponseError) as error:
            if error.status_code in {404, 409, 412}:
                raise FileExistsError from None
            raise

    async def delete(self, partition: str, key: str) -> None:
        try:
            await self.container.delete_item(key, partition_key=partition)
        except CosmosResourceNotFoundError:
            pass

    async def scan(self, partition: str, prefix: str) -> AsyncIterator[Document]:
        async for item in self.container.query_items(
            query="SELECT * FROM c WHERE STARTSWITH(c.id, @prefix)",
            parameters=[{"name": "@prefix", "value": prefix}],
            partition_key=partition,
        ):
            yield dict(item)


@dataclass(frozen=True)
class Mutation:
    actor: Actor
    key: str
    digest: str
    correlation: str

    @property
    def operation(self) -> str:
        return sha256(f"{self.actor.subject}:{self.key}".encode()).hexdigest()


def conflict() -> Refusal:
    return Refusal("version_conflict", status=409)


def revision() -> str:
    return f'"{uuid4().hex}"'


class Store:
    def __init__(
        self,
        settings: Settings,
        control: Documents,
        records: Documents,
        audit: Sink,
        now: Clock,
        telemetry: Telemetry | None = None,
    ) -> None:
        self.settings = settings
        self.partition = settings.tenant
        self.control = control
        self.records = records
        self.now = now
        self.telemetry = telemetry or Telemetry(settings.environment)
        self.journal = Journal(self.partition, control, audit, now, self.telemetry)

    async def _find(self, key: str) -> Document | None:
        try:
            return await self.control.read(self.partition, key)
        except KeyError:
            return None

    async def _get(self, key: str) -> Document:
        item = await self._find(key)
        if not item:
            raise Refusal("not_found", status=404)
        return item

    async def _fence(self, entries: dict[str, Document]) -> None:
        # Session-consistent reads alone cannot authorize disclosure across replicas.
        try:
            await self.control.commit(
                self.partition, {key: (doc["_etag"], doc) for key, doc in entries.items()}
            )
        except FileExistsError:
            raise conflict() from None

    async def _quota(self, writes: Batch, scope: str, delta: int, maximum: int) -> None:
        key = "quota:" + scope
        current = await self._find(key) or {}
        count = current.get("count", 0) + delta
        self.telemetry.signals[Signal.SATURATION].record(count / maximum)
        if count > maximum:
            raise Refusal("limit_exceeded")
        if count < 0:
            raise conflict()
        writes[key] = (current.get("_etag"), {"count": count})

    async def replay(self, op: Mutation) -> Document | None:
        previous = await self._find("op:" + op.operation)
        if previous is None:
            return None
        if previous["digest"] != op.digest:
            raise conflict()
        authorize(
            self.settings,
            op.actor,
            previous["permission"],
            real=previous["real"],
            owner=op.actor.subject,
        )
        for key in previous["intents"]:
            intent = await self._find(key)
            if intent:
                await self.journal.project(key, intent["event"])
        return dict(previous["result"])

    async def _commit(
        self,
        op: Mutation,
        writes: Batch,
        result: Document,
        action: Action,
        kind: str,
        entity: str,
        *,
        permission: str,
        real: bool,
        reclassified: bool = False,
        consumed: str | None = None,
    ) -> Document:
        intents = {}
        events = [(action, entity)]
        if reclassified:
            events.append((Action.CLASSIFY, entity))
        if consumed:
            events.append((Action.DISCARD, consumed))
        for event, subject in events:
            key = f"audit:{op.operation}:{event}"
            intents[key] = self.journal.intent(
                op.actor.subject, op.correlation, event, kind, subject, result.get("version", "")
            )
            writes[key] = (None, {"event": intents[key]})
        writes["op:" + op.operation] = (
            None,
            {
                "result": result,
                "digest": op.digest,
                "permission": permission,
                "real": real,
                "intents": list(intents),
            },
        )
        try:
            await self.control.commit(self.partition, writes)
        except (FileExistsError, TimeoutError, CosmosHttpResponseError) as failure:
            # A lost response may have committed. Never promote a second copy or
            # remove an uncertain destination based on a stale negative read.
            previous = await self.replay(op)
            if previous is not None:
                return previous
            if isinstance(failure, FileExistsError):
                for marker in writes:
                    if marker.startswith("stage:"):
                        staged = await self._find(marker)
                        if staged and not staged.get("committed"):
                            await self._fence({marker: staged})
                            await self._reclaim(marker, staged["publication"])
                raise conflict() from None
            raise
        for key, intent in intents.items():
            await self.journal.project(key, intent)
        return result

    async def _body(self, pointer: Document) -> Document:
        publication = pointer["publication"]
        for attempt in range(3):
            try:
                item = await self.records.read(self.partition + ":" + publication, publication)
                return dict(item["content"])
            except KeyError:
                if attempt == 2:
                    break
                await asyncio.sleep(0.01 * (2**attempt))
        raise Refusal("dependency_unavailable", status=503)

    async def _stage(self, writes: Batch, content: Document) -> str:
        # Bulk case text/audio never belongs in a Cosmos version or draft.
        if content.get("source") == "recorded_calls" and content.get("classification") != "real":
            raise Refusal("recorded_calls_require_real", "classification")
        if content.get("cases"):
            raise Refusal("unverified_origin", "cases")
        size = len(json.dumps(content, allow_nan=False).encode())
        self.telemetry.signals[Signal.SATURATION].record(size / 2_000_000)
        if size > 1_900_000:
            raise Refusal("limit_exceeded")
        publication = uuid4().hex
        marker = "stage:" + publication
        await self.control.commit(
            self.partition,
            {marker: (None, {"started": self.now().timestamp(), "publication": publication})},
        )
        staged = await self._get(marker)
        await self.records.commit(
            self.partition + ":" + publication, {publication: (None, {"content": content})}
        )
        if await self._body(staged) != content:
            raise Refusal("dependency_unavailable", status=503)
        writes[marker] = (staged["_etag"], {"committed": True, "ttl": 300})
        return publication

    async def _reclaim(self, key: str, publication: str) -> None:
        bucket = self.partition + ":" + publication
        await self.records.delete(bucket, publication)
        try:
            await self.records.read(bucket, publication)
        except KeyError:
            await self.control.delete(self.partition, key)
            return
        raise TimeoutError("deletion_unverified")

    async def recover(self) -> None:
        """Drain durable work after a crash; fence abandoned staging before reclaiming."""
        await self.journal.drain()
        async for item in self.control.scan(self.partition, "stage:"):
            if item.get("committed") or item["started"] > self.now().timestamp() - 300:
                continue
            try:
                await self._fence({item["id"]: item})
            except Refusal:
                continue
            await self._reclaim(item["id"], item["publication"])
        async for item in self.control.scan(self.partition, "gc:"):
            await self._reclaim(item["id"], item["publication"])
        async for item in self.control.scan(self.partition, "remove:"):
            await self._sweep(item)

    async def publish(
        self,
        op: Mutation,
        kind: str,
        content: Document,
        asset: str | None = None,
        expected: str | None = None,
        draft: Document | None = None,
    ) -> Document:
        authorize(self.settings, op.actor, "write")
        if previous := await self.replay(op):
            return previous
        writes: Batch = {}
        if draft:
            pointer = await self._draft_pointer(op.actor, draft["draftId"])
            if (
                pointer["etag"] != draft["etag"]
                or pointer["kind"] != kind
                or pointer.get("baseEtag") != expected
                or pointer.get("baseId") != asset
            ):
                raise conflict()
            if await self._body(pointer) != content:
                raise conflict()
            await self._consume(writes, pointer)
        new = asset is None
        asset = asset or (pointer["assetId"] if draft else uuid4().hex)
        head_key = f"head:{kind}:{asset}"
        head: Document = {}
        if new:
            if expected is not None:
                raise conflict()
            await self._quota(writes, kind, 1, LIMITS[kind])
        else:
            head = await self._get(head_key)
            if head.get("deletedAt") or expected != head["etag"]:
                raise conflict()
        was_real = head.get("policy") == "real"
        real = content.get("classification") == "real"
        authorize(self.settings, op.actor, "write", real=real or was_real)
        if was_real and not real:
            raise Refusal("classification_downgrade", "classification")
        if kind == "callers":
            writes.update(await judge_fences(content, self._find))
        number = head.get("counter", 0) + 1
        version = f"v{number}"
        etag = revision()
        publication = await self._stage(writes, content)
        writes[head_key] = (
            head.get("_etag"),
            {
                "counter": number,
                "latest": version,
                "etag": etag,
                "policy": content.get("classification", "synthetic"),
            },
        )
        locator: Document = {
            "publication": publication,
            "updatedAt": self.now().isoformat(),
            "count": len(content.get("cases", [])),
        }
        if kind == "callers":
            origin = pointer.get("callerOrigin") if draft else op.actor.caller_origin
            locator["reviewState"] = review_state(origin)
        writes[f"pin:{kind}:{asset}:{version}"] = (None, locator)
        result = await self._commit(
            op,
            writes,
            {"id": asset, "version": version, "etag": etag, "kind": kind},
            Action.CREATE if new else Action.VERSION,
            kind,
            asset,
            permission="draft" if draft else "write",
            real=real,
            reclassified=not new
            and kind == "datasets"
            and head["policy"] != content["classification"],
            consumed=draft["draftId"] if draft else None,
        )
        if draft:
            await self._cleanup(pointer["publication"])
        return result

    async def snapshot(
        self, actor: Actor, kind: str, asset: str, version: str | None = None
    ) -> Document:
        head_key = f"head:{kind}:{asset}"
        head = await self._get(head_key)
        authorize(self.settings, actor, "read", real=head["policy"] == "real")
        version = version or head["latest"]
        if not version:
            raise Refusal("not_found", status=404)
        key = f"pin:{kind}:{asset}:{version}"
        pin = await self._get(key)
        deleted = pin.get("deletedAt") or head.get("deletedAt")
        result: Document = {"id": asset, "version": version}
        if deleted:
            result["deletedAt"] = deleted
            if kind == "datasets":
                result["counts"] = {"cases": pin["count"]}
        else:
            content = await self._body(pin)
            result.update(
                kind=kind,
                etag=head["etag"],
                content=content,
                updatedAt=pin["updatedAt"],
                name=content["name"],
            )
            if kind == "datasets":
                result.update(nextExpiryAt=None, expiredCases=[], pinnable=True, reasonCode=None)
            if kind == "callers":
                result["reviewState"] = pin["reviewState"]
        await self._fence({head_key: head, key: pin})
        return result

    async def _draft_pointer(self, actor: Actor, draft: str, *, discard: bool = False) -> Document:
        pointer = await self._get("draft:" + draft)
        if pointer.get("closed"):
            raise Refusal("not_found", status=404)
        authorize(
            self.settings,
            actor,
            "discard" if discard else "draft",
            owner=pointer["owner"],
            real=pointer["real"],
        )
        return pointer

    async def _base(self, pointer: Document) -> Batch:
        if not pointer.get("baseId"):
            return {}
        key = f"head:{pointer['kind']}:{pointer['baseId']}"
        head = await self._get(key)
        if head.get("deletedAt"):
            raise Refusal("not_found", status=404)
        pointer["real"] |= head["policy"] == "real"
        return {key: (head["_etag"], head)}

    async def draft(self, actor: Actor, draft: str) -> Document:
        pointer = await self._draft_pointer(actor, draft)
        base = await self._base(pointer)
        authorize(self.settings, actor, "draft", owner=pointer["owner"], real=pointer["real"])
        changes = await self._body(pointer)
        await self._fence({"draft:" + draft: pointer, **{k: v for k, (_, v) in base.items()}})
        result: Document = {
            k: pointer[k]
            for k in ("draftId", "assetId", "kind", "etag", "baseVersion", "baseEtag")
            if k in pointer
        }
        return {**result, "changes": changes, "staging": []}

    async def create_draft(
        self,
        op: Mutation,
        kind: str,
        changes: Document,
        asset: str | None = None,
        expected: str | None = None,
    ) -> Document:
        authorize(self.settings, op.actor, "draft", owner=op.actor.subject)
        if previous := await self.replay(op):
            return previous
        draft = uuid4().hex
        pointer = {
            "owner": op.actor.subject,
            "kind": kind,
            "assetId": asset or uuid4().hex,
            "baseId": asset,
            "draftId": draft,
            "real": False,
        }
        if op.actor.caller_origin:
            if kind != "callers" or asset is not None:
                raise Refusal("unverified_origin")
            pointer["callerOrigin"] = op.actor.caller_origin
        writes = await self._base(pointer)
        if asset:
            head = writes[f"head:{kind}:{asset}"][1]
            if expected != head["etag"]:
                raise conflict()
            pointer.update(baseEtag=expected, baseVersion=head["latest"])
            slot = f"owner:{op.actor.subject}:{kind}:{asset}"
            reserved = await self._find(slot) or {}
            if reserved.get("draftId"):
                raise conflict()
            writes[slot] = (reserved.get("_etag"), {"draftId": draft})
            pointer["slot"] = slot
        else:
            await self._quota(writes, "draft:" + op.actor.subject, 1, 20)
        return await self._save_draft(op, pointer, changes, writes)

    async def update_draft(
        self, op: Mutation, draft: str, changes: Document, expected: str
    ) -> Document:
        if previous := await self.replay(op):
            return previous
        pointer = await self._draft_pointer(op.actor, draft)
        if pointer["etag"] != expected:
            raise conflict()
        writes = await self._base(pointer)
        return await self._save_draft(op, pointer, changes, writes)

    async def _save_draft(
        self, op: Mutation, pointer: Document, changes: Document, writes: Batch
    ) -> Document:
        if pointer["real"] and changes.get("classification", "real") != "real":
            raise Refusal("classification_downgrade", "classification")
        pointer["real"] |= changes.get("classification") == "real"
        authorize(self.settings, op.actor, "draft", owner=pointer["owner"], real=pointer["real"])
        if pointer["kind"] == "callers":
            writes.update(await judge_fences(changes, self._find))
        old = pointer.get("publication")
        if old:
            writes["gc:" + old] = (None, {"publication": old, "asset": pointer["assetId"]})
        pointer.update(publication=await self._stage(writes, changes), etag=revision())
        draft = pointer["draftId"]
        writes["draft:" + draft] = (pointer.get("_etag"), pointer)
        result = await self._commit(
            op,
            writes,
            {"draftId": draft, "etag": pointer["etag"]},
            Action.DRAFT,
            pointer["kind"],
            draft,
            permission="draft",
            real=pointer["real"],
        )
        if old:
            await self._cleanup(old)
        return result

    async def _consume(self, writes: Batch, pointer: Document) -> None:
        writes["draft:" + pointer["draftId"]] = (pointer["_etag"], {"closed": True})
        if slot := pointer.get("slot"):
            reserved = await self._get(slot)
            if reserved.get("draftId") != pointer["draftId"]:
                raise conflict()
            writes[slot] = (reserved["_etag"], {})
        else:
            await self._quota(writes, "draft:" + pointer["owner"], -1, 20)
        publication = pointer["publication"]
        writes["gc:" + publication] = (
            None,
            {"publication": publication, "asset": pointer["assetId"]},
        )

    async def _cleanup(self, publication: str) -> bool:
        try:
            await self._reclaim("gc:" + publication, publication)
            return True
        except TimeoutError, CosmosHttpResponseError:
            self.telemetry.failure("store")
            return False

    async def discard(self, op: Mutation, draft: str, expected: str) -> bool:
        previous = await self.replay(op)
        if not previous:
            pointer = await self._draft_pointer(op.actor, draft, discard=True)
            if pointer["etag"] != expected:
                raise conflict()
            writes: Batch = {}
            await self._consume(writes, pointer)
            previous = await self._commit(
                op,
                writes,
                {"publication": pointer["publication"]},
                Action.DISCARD,
                pointer["kind"],
                draft,
                permission="discard",
                real=pointer["real"],
            )
        return await self._cleanup(previous["publication"])

    async def remove(self, op: Mutation, kind: str, asset: str, version: str | None = None) -> bool:
        authorize(self.settings, op.actor, "delete")
        previous = await self.replay(op)
        if previous is None:
            key = f"head:{kind}:{asset}"
            head = await self._get(key)
            if head.get("deletedAt"):
                raise Refusal("not_found", status=404)
            writes: Batch = {key: (head["_etag"], head)}
            deleted = self.now().isoformat()
            head["etag"] = revision()
            if version:
                if kind != "datasets":
                    raise Refusal("immutable_version", status=405)
                pin_key = f"pin:{kind}:{asset}:{version}"
                pin = await self._get(pin_key)
                if pin.get("deletedAt"):
                    raise Refusal("not_found", status=404)
                publication = self._tombstone(writes, asset, pin_key, pin, deleted)
                if head["latest"] == version:
                    head["latest"] = None
                    for n in range(int(version[1:]) - 1, 0, -1):
                        older = await self._get(f"pin:{kind}:{asset}:v{n}")
                        if not older.get("deletedAt"):
                            writes[f"pin:{kind}:{asset}:v{n}"] = (older["_etag"], older)
                            head["latest"] = f"v{n}"
                            break
                result = {"publication": publication, "version": version}
            else:
                head.update(deletedAt=deleted, latest=None)
                await self._quota(writes, kind, -1, LIMITS[kind])
                result = {
                    "kind": kind,
                    "asset": asset,
                    "deletedAt": deleted,
                    "counter": head["counter"],
                    "marker": "remove:" + op.operation,
                }
                result.update(actor=op.actor.subject, correlation=op.correlation)
                writes[result["marker"]] = (None, result)
            previous = await self._commit(
                op,
                writes,
                result,
                Action.DELETE,
                kind,
                asset,
                permission="delete",
                real=head["policy"] == "real",
            )
        if version:
            return await self._cleanup(previous["publication"])
        return await self._sweep(previous)

    @staticmethod
    def _tombstone(writes: Batch, asset: str, key: str, pin: Document, deleted: str) -> str:
        publication = str(pin["publication"])
        writes[key] = (pin["_etag"], {"deletedAt": deleted, "count": pin["count"]})
        writes["gc:" + publication] = (
            None,
            {"publication": publication, "asset": asset},
        )
        return publication

    async def _sweep(self, marker: Document) -> bool:
        asset, kind = marker["asset"], marker["kind"]
        try:
            for n in range(1, marker["counter"] + 1):
                key = f"pin:{kind}:{asset}:v{n}"
                pin = await self._get(key)
                if not pin.get("deletedAt"):
                    writes: Batch = {}
                    self._tombstone(writes, asset, key, pin, marker["deletedAt"])
                    await self.control.commit(self.partition, writes)
            async for item in self.control.scan(self.partition, "draft:"):
                if item.get("baseId") == asset and item["kind"] == kind:
                    writes = {}
                    await self._consume(writes, item)
                    event_key = f"audit:{marker['marker']}:{item['draftId']}"
                    event = self.journal.intent(
                        marker["actor"],
                        marker["correlation"],
                        Action.DISCARD,
                        kind,
                        item["draftId"],
                        item.get("baseVersion", ""),
                    )
                    writes[event_key] = (None, {"event": event})
                    await self.control.commit(self.partition, writes)
                    await self.journal.project(event_key, event)
            async for item in self.control.scan(self.partition, "gc:"):
                if item["asset"] == asset:
                    await self._reclaim(item["id"], item["publication"])
            await self.control.delete(self.partition, marker["marker"])
            return True
        except TimeoutError, CosmosHttpResponseError, FileExistsError:
            self.telemetry.failure("store")
            return False
