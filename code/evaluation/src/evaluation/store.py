"""Publish staged evaluation records through one conditional organization transaction."""

import asyncio
import hmac
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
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
from evaluation.datasets import (
    MAX_CASES,
    Catalogue,
    origin_of,
    require_policy,
    validate_dataset,
)
from evaluation.manifests import (
    CHUNK_SIZE,
    Entries,
    Manifest,
    fields,
    member,
    publication_manifest,
    read_entries,
    references,
    validate_entry,
)
from evaluation.media import Blob, Media, pcm
from evaluation.observability import Signal, Telemetry
from evaluation.policy import Actor, Batch, Clock, Document, attest, authorize, restricted
from evaluation.ratings import TARGET, RunResolver, make_rating, validate_input
from evaluation.retention import projection, sample_key
from evaluation.settings import Settings
from evaluation.validation import Refusal, validate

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

    async def metadata(self, partition: str, key: str) -> Document | None:
        # Project policy only, including for legacy bodies whose locator predates it.
        async for item in self.container.query_items(
            query="SELECT c.id, c.content.source, c.content.classification FROM c WHERE c.id = @id",
            parameters=[{"name": "@id", "value": key}],
            partition_key=partition,
        ):
            return dict(item)
        return None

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
        *,
        blob: Blob | None = None,
        catalogue: Catalogue | None = None,
        resolve_run: RunResolver | None = None,
    ) -> None:
        self.settings = settings
        self.partition = settings.tenant
        self.control = control
        self.records = records
        self.now = now
        self.telemetry = telemetry or Telemetry(settings.environment)
        self.journal = Journal(self.partition, control, audit, now, self.telemetry)
        self.media = Media(blob, self.telemetry)
        self.catalogue = catalogue or Catalogue("unconfigured", frozenset(), frozenset())
        self.resolve_run = resolve_run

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
        result = previous["result"]
        if "ratingId" in result:
            pointer = await self._get("rating:" + result["ratingId"])
            guards = await self._rating_guards(op.actor, pointer["target"])
            if guards:
                await self._fence(guards)
        elif "id" in result:
            kind, asset = result["kind"], result["id"]
            head_key = f"head:{kind}:{asset}"
            pin_key = f"pin:{kind}:{asset}:{result['version']}"
            head, pin = await self._get(head_key), await self._get(pin_key)
            authorize(self.settings, op.actor, "read", real=restricted(head))
            await self._eligible_entries(pin)
            await self._fence({head_key: head, pin_key: pin})
        elif "draftId" in result:
            draft = result["draftId"]
            pointer = await self._draft_pointer(op.actor, draft)
            base = await self._base(pointer)
            await self._fence({"draft:" + draft: pointer, **{k: v for k, (_, v) in base.items()}})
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
        publication: str = pointer["publication"]
        bucket = self.partition + ":" + pointer.get("recordBucket", publication)
        for attempt in range(3):
            try:
                item = await self.records.read(bucket, publication)
                return dict(item["content"])
            except KeyError:
                if attempt == 2:
                    break
                await asyncio.sleep(0.01 * (2**attempt))
        raise Refusal("dependency_unavailable", status=503)

    async def _entries(self, pointer: Document) -> Entries:
        return await read_entries(
            self.records, self.partition + ":" + pointer["publication"], pointer.get("count", 0)
        )

    async def _restricted(self, pointer: Document) -> bool:
        if restricted(pointer):
            return True
        if pointer.get("deletedAt") or not pointer.get("publication"):
            return False
        publication = pointer["publication"]
        metadata = await self.records.metadata(self.partition + ":" + publication, publication)
        if metadata is None:
            raise Refusal("dependency_unavailable", status=503)
        return restricted(metadata)

    async def _eligible_entries(self, pointer: Document) -> Entries:
        if await self._restricted(pointer):
            raise Refusal("real_data_disabled", status=403)
        if pointer.get("deletedAt"):
            return {}
        entries = await self._entries(pointer)
        if any(restricted(entry) for entry in entries.values()):
            raise Refusal("real_data_disabled", status=403)
        return entries

    async def _stage(
        self,
        writes: Batch,
        content: Document,
        manifest: Manifest | None = None,
        *,
        rating_bucket: str | None = None,
    ) -> str:
        if restricted(content) or (manifest and any(map(restricted, manifest.entries.values()))):
            raise Refusal("real_data_disabled", status=403)
        if content.get("cases") and manifest is None:
            raise Refusal("unverified_origin", "cases")
        size = len(json.dumps(content, allow_nan=False).encode())
        self.telemetry.signals[Signal.SATURATION].record(size / 2_000_000)
        if size > 1_900_000:
            raise Refusal("limit_exceeded")
        if rating_bucket:
            publication: str = content["id"]
        else:
            publication = manifest.publication if manifest else uuid4().hex
        if manifest and manifest.transfers:
            self.media.storage()
        bucket = self.partition + ":" + (rating_bucket or publication)
        marker = "stage:" + publication
        stage = {
            "started": self.now().timestamp(),
            "publication": publication,
            "count": len(manifest.entries) if manifest else 0,
        }
        if rating_bucket:
            stage["recordBucket"] = rating_bucket
        await self.control.commit(self.partition, {marker: (None, stage)})
        staged = await self._get(marker)
        await self.records.commit(bucket, {publication: (None, {"content": content})})
        if await self._body(staged) != content:
            raise Refusal("dependency_unavailable", status=503)
        if manifest and manifest.entries:
            await manifest.write(self.records, bucket)
            # Only upload after every destination is discoverable on restart.
            for destination, source in manifest.transfers.items():
                if not staged.get("ready") or self.now().timestamp() - staged["started"] > 60:
                    staged.update(ready=True, started=self.now().timestamp())
                    await self.control.commit(self.partition, {marker: (staged["_etag"], staged)})
                    staged = await self._get(marker)
                    if staged.get("abandoned"):
                        raise conflict()
                # Bound a transfer within the renewed five-minute stage lease.
                async with asyncio.timeout(120):
                    await self.media.promote(destination, source)
        writes[marker] = (staged["_etag"], {"committed": True, "ttl": 300})
        return publication

    async def _unreferenced(self, marker: Document) -> set[str]:
        candidates = references(await self._entries(marker))
        if not candidates:
            return candidates
        if draft := marker.get("draftId"):
            key = "draft:" + draft
            pointer = await self._get(key)
            kept = set() if pointer.get("closed") else references(await self._entries(pointer))
            await self._fence({key: pointer})
            return candidates - kept
        asset = marker["asset"]
        key = "head:datasets:" + asset
        head = await self._get(key)
        # Read each locator by number: a stale scan could miss an entire new pin.
        for number in range(1, head["counter"] + 1):
            locator = f"pin:datasets:{asset}:v{number}"
            pin = await self._get(locator)
            if pin.get("deletedAt") or pin["publication"] == marker["publication"]:
                continue
            shared = candidates.intersection(references(await self._entries(pin)))
            if shared:
                # A stale, already tombstoned pin cannot take responsibility for cleanup.
                await self._fence({locator: pin})
                candidates.difference_update(shared)
                if not candidates:
                    break
        await self._fence({key: head})
        return candidates

    async def erase_record(self, publication: str, key: str) -> None:
        bucket = self.partition + ":" + publication
        await self.records.delete(bucket, key)
        if await self.records.metadata(bucket, key) is not None:
            raise TimeoutError("deletion_unverified")

    async def _reclaim(self, key: str, publication: str) -> None:
        marker = await self._find(key)
        if not marker or marker.get("committed"):
            return
        count = marker.get("count", 0)
        if count and not marker.get("erased"):
            if key.startswith("stage:"):
                candidates = set()
                if marker.get("ready"):
                    candidates = {
                        ref
                        for ref in references(await self._entries(marker))
                        if ref.rsplit("/", 1)[-1] in {publication, publication + ".json"}
                    }
            else:
                candidates = await self._unreferenced(marker)
            for ref in candidates:
                await self.media.erase(ref)
                sample = sample_key({"textRef": ref})
                state = await self._find(sample)
                if state:
                    if legacy := state.get("publication"):
                        await self.erase_record(legacy, legacy)
                    await self.control.delete(self.partition, sample)
            marker["erased"] = True
            await self.control.commit(self.partition, {key: (marker["_etag"], marker)})
        for item in [*(f"cases:{offset}" for offset in range(0, count, CHUNK_SIZE)), publication]:
            await self.erase_record(marker.get("recordBucket", publication), item)
        await self.control.delete(self.partition, key)

    async def recover(self) -> None:
        """Drain durable work after a crash; fence abandoned staging before reclaiming."""
        async for item in self.control.scan(self.partition, "stage:"):
            if item.get("committed") or item["started"] > self.now().timestamp() - 300:
                continue
            try:
                item["abandoned"] = True
                await self._fence({item["id"]: item})
            except Refusal:
                continue
            await self._reclaim(item["id"], item["publication"])
        async for item in self.control.scan(self.partition, "gc:"):
            await self._reclaim(item["id"], item["publication"])
        async for item in self.control.scan(self.partition, "remove:"):
            await self._sweep(item)
        await self.journal.drain()

    async def _source(self, op: Mutation, origin: Document, writes: Batch) -> Document:
        if origin["kind"] == "trusted_source_reference":
            return attest(self.settings, origin, self.now())
        asset, version = origin["datasetId"], origin["version"]
        key = "head:datasets:" + asset
        head = await self._get(key)
        try:
            authorize(self.settings, op.actor, "read", real=restricted(head))
            pin = await self._get(f"pin:datasets:{asset}:{version}")
            if head.get("deletedAt") or pin.get("deletedAt"):
                raise Refusal("not_found", status=404)
            entry = member(await self._eligible_entries(pin), origin["caseId"])
        except Refusal as error:
            if error.status == 403:
                await self.journal.record(
                    "audit:" + uuid4().hex,
                    self.journal.intent(
                        op.actor.subject,
                        op.correlation,
                        Action.READ,
                        "datasets",
                        asset,
                        version,
                        denied=True,
                    ),
                )
            raise
        writes.setdefault(key, (head["_etag"], head))
        return {
            **entry,
            "sourcePolicy": head["policy"],
        }

    async def _base_entries(
        self, asset: str, version: str | None, kind: str = "datasets"
    ) -> Entries:
        if not version:
            return {}
        pin = await self._get(f"pin:{kind}:{asset}:{version}")
        if pin.get("deletedAt"):
            raise conflict()
        return await self._eligible_entries(pin)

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
            authorize(self.settings, op.actor, "write", real=restricted(head))
            if head.get("deletedAt") or expected != head["etag"]:
                raise conflict()
        base = await self._base_entries(asset, head.get("latest"), kind)
        if kind == "datasets" and content.get("classification") != "real":
            validate_dataset(content, partial=False, manifest=bool(draft))
        reclassified = (
            not new and kind == "datasets" and head["policy"] != content["classification"]
        )
        try:
            authorize(
                self.settings, op.actor, "write", real=restricted(content) or restricted(head)
            )
            if reclassified:
                require_policy({"sourcePolicy": head["policy"]}, content["classification"])
        except Refusal:
            if reclassified:
                await self.journal.record(
                    "audit:" + uuid4().hex,
                    self.journal.intent(
                        op.actor.subject,
                        op.correlation,
                        Action.CLASSIFY,
                        kind,
                        asset,
                        head.get("latest") or "",
                        denied=True,
                    ),
                )
            raise
        if kind == "callers":
            writes.update(await judge_fences(content, self._find))
        number = head.get("counter", 0) + 1
        version = f"v{number}"
        etag = revision()
        manifest = None
        if kind == "datasets" and content.get("cases"):
            manifest = Manifest(asset, version)
            await publication_manifest(
                manifest,
                content["cases"],
                base,
                await self._entries(pointer) if draft else {},
                lambda origin: self._source(op, origin, writes),
                self.media,
                self.catalogue,
                content["classification"],
                self.now().isoformat(),
            )
            content = {**content, "cases": list(manifest.entries)}
        publication = await self._stage(writes, content, manifest)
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
            if origin:
                locator["callerOrigin"] = origin
        elif kind == "judges":
            locator["scope"] = content["scope"]
        writes[f"pin:{kind}:{asset}:{version}"] = (None, locator)
        result = await self._commit(
            op,
            writes,
            {"id": asset, "version": version, "etag": etag, "kind": kind},
            Action.CREATE if new else Action.VERSION,
            kind,
            asset,
            permission="draft" if draft else "write",
            real=False,
            reclassified=reclassified,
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
        authorize(self.settings, actor, "read", real=restricted(head))
        version = version or head["latest"]
        if not version:
            raise Refusal("not_found", status=404)
        key = f"pin:{kind}:{asset}:{version}"
        pin = await self._get(key)
        await self._eligible_entries(pin)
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
                result.update(projection({}, self.now()))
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
            real=restricted(pointer),
        )
        if not discard:
            await self._eligible_entries(pointer)
        return pointer

    @asynccontextmanager
    async def case_read(
        self, actor: Actor, asset: str, version: str | None = None
    ) -> AsyncIterator[tuple[str, Entries]]:
        if version is None:
            pointer = await self._draft_pointer(actor, asset)
            if pointer["kind"] != "datasets":
                raise Refusal("not_found", status=404)
            base = await self._base(pointer)
            guards = {"draft:" + asset: pointer, **{k: v for k, (_, v) in base.items()}}
            entries = await self._entries(pointer)
        else:
            key = "head:datasets:" + asset
            head = await self._get(key)
            authorize(self.settings, actor, "read", real=restricted(head))
            pin = f"pin:datasets:{asset}:{version}"
            pointer = await self._get(pin)
            if head.get("deletedAt") or pointer.get("deletedAt"):
                raise Refusal("not_found", status=404)
            guards = {key: head, pin: pointer}
            entries = await self._eligible_entries(pointer)
        yield pointer["publication"], entries
        await self._fence(guards)

    async def _rating_guards(self, actor: Actor, target: Document) -> dict[str, Document]:
        authorize(self.settings, actor, "read")
        validate(TARGET, target)
        denied = Refusal("permission_denied", status=403)
        if "runId" in target:
            if self.resolve_run is None:
                raise denied
            policy = await self.resolve_run(actor, target["runId"], target["itemId"])
            if policy == "real":
                raise Refusal("real_data_disabled", status=403)
            if policy not in ("synthetic", "none"):
                raise denied
            return {}

        key = "head:datasets:" + target["datasetId"]
        head = await self._find(key)
        if not head or head.get("deletedAt"):
            raise denied
        authorize(self.settings, actor, "read", real=restricted(head))
        pin = f"pin:datasets:{target['datasetId']}:{target['version']}"
        pointer = await self._find(pin)
        if not pointer or target["caseId"] not in await self._eligible_entries(pointer):
            raise denied
        return {key: head, pin: pointer}

    async def _check_rating_read(
        self, actor: Actor, target: Document, guards: dict[str, Document]
    ) -> None:
        if guards:
            await self._fence(guards)
        else:
            await self._rating_guards(actor, target)

    @staticmethod
    def _rating_bucket(target: Document) -> str:
        return "ratings:" + sha256(json.dumps(target, sort_keys=True).encode()).hexdigest()

    async def rate(self, op: Mutation, body: Document) -> Document:
        authorize(self.settings, op.actor, "rate")
        validate_input(body)
        if receipt := await self.replay(op):
            return receipt
        target = body["target"]
        guards = await self._rating_guards(op.actor, target)
        judge = body["judgeId"]
        key = "head:judges:" + judge
        head = await self._find(key)
        pin = await self._find(f"pin:judges:{judge}:{body['judgeVersion']}")
        if not head or head.get("deletedAt") or not pin or pin.get("deletedAt"):
            raise Refusal("unknown_target", "judgeVersion")
        authorize(
            self.settings, op.actor, "read", real=restricted(head) or await self._restricted(pin)
        )
        scale = (await self._body(pin))["scale"]
        guards[key] = head
        writes: Batch = {k: (v["_etag"], v) for k, v in guards.items()}
        previous = None
        if predecessor := body.get("supersedes"):
            pointer = await self._find("rating:" + predecessor)
            if not pointer or pointer["target"] != target:
                raise Refusal("invalid_rating", "supersedes")
            previous = await self._body(pointer)
        rating = make_rating(body, scale, op.actor.subject, self.now(), previous)
        rating_id = rating["id"]
        if predecessor:
            # Create-only: two concurrent corrections cannot fork a chain.
            writes["successor:" + predecessor] = (None, {"ratingId": rating_id})
        bucket = self._rating_bucket(target)
        count = await self._find(bucket) or {"total": 0, "cursorSeed": uuid4().hex}
        position = count["total"]
        writes[bucket] = (count.get("_etag"), {**count, "total": position + 1})
        writes[f"{bucket}:{position}"] = (None, {"ratingId": rating_id})
        writes["rating:" + rating_id] = (
            None,
            {"target": target, "publication": rating_id, "recordBucket": bucket},
        )
        await self._stage(writes, rating, rating_bucket=bucket)
        if "runId" in target:
            await self._rating_guards(op.actor, target)
        return await self._commit(
            op,
            writes,
            {"ratingId": rating_id},
            Action.RATE,
            "ratings",
            rating_id,
            permission="rate",
            real=False,
        )

    async def rating(self, actor: Actor, rating_id: str) -> Document:
        authorize(self.settings, actor, "read")
        pointer = await self._get("rating:" + rating_id)
        target = pointer["target"]
        guards = await self._rating_guards(actor, target)
        rating = await self._body(pointer)
        await self._check_rating_read(actor, target, guards)
        return rating

    async def ratings(
        self, actor: Actor, target: Document, limit: int, cursor: str | None
    ) -> Document:
        guards = await self._rating_guards(actor, target)
        bucket = self._rating_bucket(target)
        count = await self._find(bucket)
        total = count["total"] if count else 0

        def token(offset: int) -> str:
            if not count:
                raise Refusal("invalid_text", "cursor")
            scope = f"{actor.subject}:{limit}:{offset}".encode()
            signature = hmac.digest(count["cursorSeed"].encode(), scope, "sha256")
            return f"{offset}." + signature.hex()

        start = 0
        if cursor is not None:
            offset = cursor.partition(".")[0]
            if not offset.isascii() or not offset.isdecimal() or len(offset) > 16:
                raise Refusal("invalid_text", "cursor")
            start = int(offset)
            if (
                not 0 < start < total
                or start % limit
                or not hmac.compare_digest(token(start).encode(), cursor.encode())
            ):
                raise Refusal("invalid_text", "cursor")
        end = min(start + limit, total)
        items = []
        for position in range(start, end):
            entry = await self._find(f"{bucket}:{position}")
            if not entry:
                raise Refusal("dependency_unavailable", status=503)
            items.append(
                await self._body({"publication": entry["ratingId"], "recordBucket": bucket})
            )
        counts = await self.visible_counts(actor)
        await self._check_rating_read(actor, target, guards)
        return {
            "items": items,
            "total": total,
            "counts": counts,
            "nextCursor": token(end) if end < total else None,
        }

    async def visible_heads(self, actor: Actor) -> AsyncIterator[tuple[str, str, str]]:
        authorize(self.settings, actor, "read")
        async for head in self.control.scan(self.partition, "head:"):
            if head.get("deletedAt") or not head.get("latest"):
                continue
            _, kind, asset = head["id"].split(":")
            try:
                authorize(self.settings, actor, "read", real=restricted(head))
                await self._base_entries(asset, head["latest"], kind)
            except Refusal as error:
                if error.status != 403:
                    raise
                continue
            yield kind, asset, head["latest"]

    async def visible_counts(self, actor: Actor) -> dict[str, int]:
        counts = dict.fromkeys(LIMITS, 0)
        async for kind, _, _ in self.visible_heads(actor):
            counts[kind] += 1
        return counts

    async def _base(self, pointer: Document) -> Batch:
        if not pointer.get("baseId"):
            return {}
        key = f"head:{pointer['kind']}:{pointer['baseId']}"
        head = await self._get(key)
        if head.get("deletedAt"):
            raise Refusal("not_found", status=404)
        if restricted(head):
            raise Refusal("real_data_disabled", status=403)
        await self._base_entries(pointer["baseId"], head.get("latest"), pointer["kind"])
        if pointer.get("baseVersion") and pointer["baseVersion"] != head.get("latest"):
            await self._base_entries(pointer["baseId"], pointer["baseVersion"], pointer["kind"])
        return {key: (head["_etag"], head)}

    async def draft(self, actor: Actor, draft: str, *, include_staging: bool = True) -> Document:
        pointer = await self._draft_pointer(actor, draft)
        base = await self._base(pointer)
        changes = await self._body(pointer)
        staging = []
        if include_staging:
            for case_id, entry in (await self._entries(pointer)).items():
                staging.append(
                    {
                        "caseId": case_id,
                        "changes": {**fields(entry), **await self.media.content(entry)},
                        "hasAudio": "audioRef" in entry,
                    }
                )
        await self._fence({"draft:" + draft: pointer, **{k: v for k, (_, v) in base.items()}})
        result: Document = {
            k: pointer[k]
            for k in ("draftId", "assetId", "kind", "etag", "baseVersion", "baseEtag")
            if k in pointer
        }
        return {**result, "changes": changes, "staging": staging}

    async def change_case(
        self,
        op: Mutation,
        draft: str,
        expected: str,
        data: Document | bytes,
        case_id: str | None = None,
    ) -> Document:
        pointer = await self._draft_pointer(op.actor, draft)
        writes = await self._base(pointer)
        if pointer["kind"] != "datasets":
            raise Refusal("not_found", status=404)
        if previous := await self.replay(op):
            return previous
        if pointer["etag"] != expected:
            raise conflict()
        changes = await self._body(pointer)
        manifest = Manifest(
            pointer["assetId"], "draft-" + draft, entries=await self._entries(pointer)
        )
        if case_id is None:
            ids = changes.setdefault("cases", [])
            if len(ids) >= MAX_CASES:
                raise Refusal("limit_exceeded", "cases")
            if not isinstance(data, dict) or set(data) != {"origin"}:
                raise Refusal("unverified_origin", "origin")
            origin = origin_of(data["origin"])
            case_id = uuid4().hex
            ids.append(case_id)
            if origin["kind"] == "fresh_upload":
                manifest.entries[case_id] = {}
            else:
                source = await self._source(op, origin, writes)
                policy = changes.get("classification", "none")
                require_policy(source, policy)
                if "binding" in source:
                    manifest.entries[case_id] = source
                else:
                    await validate_entry(source, self.media, self.catalogue, policy)
                    manifest.copy(case_id, source)
        else:
            entry = member(manifest.entries, case_id)
            if "sourcePolicy" in entry and "binding" not in entry:
                raise Refusal("unverified_origin", "origin")
            if isinstance(data, bytes):
                data = pcm(data)
                if "turns" in await self.media.content(entry):
                    raise Refusal("invalid_text", "channel")
            manifest.edit(case_id, data, self.now().isoformat(), self.catalogue, partial=True)
        return await self._save_draft(op, pointer, changes, writes, manifest, case_id)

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
        self,
        op: Mutation,
        pointer: Document,
        changes: Document,
        writes: Batch,
        manifest: Manifest | None = None,
        case_id: str | None = None,
    ) -> Document:
        authorize(
            self.settings, op.actor, "draft", owner=pointer["owner"], real=restricted(changes)
        )
        if pointer["kind"] == "callers":
            writes.update(await judge_fences(changes, self._find))
        old = pointer.get("publication")
        if pointer["kind"] == "datasets" and manifest is None:
            validate_dataset(changes, partial=True, manifest=True)
            ids = changes.get("cases", [])
            staged = await self._entries(pointer) if old else {}
            base = (
                await self._base_entries(pointer["assetId"], pointer.get("baseVersion"))
                if ids
                else {}
            )
            manifest = Manifest(pointer["assetId"], "draft-" + pointer["draftId"])
            for index, item in enumerate(ids):
                entry = staged[item] if item in staged else member(base, item)
                try:
                    await validate_entry(
                        entry,
                        self.media,
                        self.catalogue,
                        changes.get("classification", "none"),
                        partial=item in staged,
                    )
                except Refusal as error:
                    raise Refusal(
                        error.code, f"cases[{index}].{error.path}", error.status
                    ) from None
                if item in staged:
                    manifest.entries[item] = entry
        if old:
            self._queue_draft_gc(writes, pointer)
        pointer.update(
            publication=await self._stage(writes, changes, manifest),
            etag=revision(),
            count=len(manifest.entries) if manifest else 0,
        )
        draft = pointer["draftId"]
        writes["draft:" + draft] = (pointer.get("_etag"), pointer)
        result = await self._commit(
            op,
            writes,
            {"draftId": draft, "etag": pointer["etag"], **({"caseId": case_id} if case_id else {})},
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
        self._queue_draft_gc(writes, pointer)

    @staticmethod
    def _queue_draft_gc(writes: Batch, pointer: Document) -> None:
        publication = pointer["publication"]
        writes["gc:" + publication] = (
            None,
            {
                "publication": publication,
                "asset": pointer["assetId"],
                "draftId": pointer["draftId"],
                "count": pointer.get("count", 0),
            },
        )

    async def _cleanup(self, publication: str) -> bool:
        try:
            await self._reclaim("gc:" + publication, publication)
            return True
        except TimeoutError, CosmosHttpResponseError, FileExistsError, Refusal:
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
                publication = await self._tombstone(writes, asset, pin_key, pin, deleted)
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

    async def _tombstone(
        self, writes: Batch, asset: str, key: str, pin: Document, deleted: str
    ) -> str:
        publication = str(pin["publication"])
        protected = await self._restricted(pin) or any(
            map(restricted, (await self._entries(pin)).values())
        )
        writes[key] = (
            pin["_etag"],
            {"deletedAt": deleted, "count": pin["count"], "real": protected},
        )
        writes["gc:" + publication] = (
            None,
            {"publication": publication, "asset": asset, "count": pin["count"]},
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
                    await self._tombstone(writes, asset, key, pin, marker["deletedAt"])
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
        except TimeoutError, CosmosHttpResponseError, FileExistsError, Refusal:
            self.telemetry.failure("store")
            return False
