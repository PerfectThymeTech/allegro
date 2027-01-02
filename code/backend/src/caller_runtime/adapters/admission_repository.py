"""Cosmos-backed store of the one admission authority item (`browser-test-authority-v1`).

Reads are strongly consistent and writes are ETag-conditioned in a single fixed partition, so two
instances can never both admit the same slot. Input and output are validated `TestAuthority`
snapshots; `verify_transition` rejects any write that would move state backwards (high-water time,
consumed nonces, attempt and settlement counters). The item has no TTL (`ttl=-1`), is never created
or reset implicitly, and storage failures surface as `AuthorityUnavailable` or `AuthorityConflict`
without storage detail.
"""

import asyncio
import json
import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Final, Literal

from azure.core import MatchConditions
from azure.core.exceptions import HttpResponseError

from caller_runtime.domain.configuration import ETAG
from caller_runtime.domain.conversation import (
    UNCONFIRMED_PREFIX,
    ResourceProgress,
    TestAuthority,
    TestSlot,
)
from caller_runtime.domain.ports import ContainerPort

AUTHORITY_ID: Final = "browser-test-authority-v1"
COSMOS_METADATA = frozenset({"_etag", "_rid", "_self", "_attachments", "_ts"})
# 10 s plus rounding: on Windows loop.time() ticks every 15.6 ms, so (t + 10) - t can exceed 10.
MAX_BUDGET_SECONDS: Final = 10.001
PHASES: Final[dict[str, frozenset[str]]] = {
    "starting": frozenset({"starting", "active", "ending"}),
    "active": frozenset({"active", "closing", "ending"}),
    "closing": frozenset({"closing", "ending"}),
    "ending": frozenset({"ending", "cleanup_pending"}),
    "cleanup_pending": frozenset({"cleanup_pending"}),
}
# Any write may prune a heartbeat older than an hour. A heartbeat older than the 20 s liveness
# window of an owner that holds no slot may also go, so a full map never blocks a live owner.
OWNER_RETENTION: Final = timedelta(hours=1)
OWNER_STALE: Final = timedelta(seconds=20)


# Why a check got no answer: the store was slow, its read failed, or the sign-in service was silent.
CheckCause = Literal["state_slow", "state_refused", "sign_in_unavailable"]


class AuthorityUnavailable(RuntimeError):
    """No usable answer; `cause` is a fixed code for the log and never text of the store."""

    def __init__(self, cause: CheckCause = "state_refused") -> None:
        super().__init__("test_authority_unavailable")
        self.cause = cause


class AuthorityConflict(RuntimeError):
    def __init__(self) -> None:
        super().__init__("test_authority_conflict")


_ENCODER = json.JSONEncoder(ensure_ascii=False, allow_nan=False, separators=(",", ":"))
_HISTORIES: Final = {"consumed_nonces", "released_turns"}


def _encode(value: object) -> bytes:
    return _ENCODER.encode(value).encode()


@dataclass(frozen=True, slots=True, repr=False)
class _AuthorityBody:
    model: TestAuthority
    core: bytes
    nonces: dict[str, str]
    nonce_bytes: int
    releases: list[dict[str, str]]
    release_bytes: int
    first_expiry: datetime | None

    @property
    def wire_size(self) -> int:
        return len(self.core) + self.nonce_bytes + self.release_bytes

    @classmethod
    def prepare(
        cls, model: TestAuthority, previous: _AuthorityBody | None = None
    ) -> _AuthorityBody:
        core = model.model_dump_json(by_alias=True, exclude=_HISTORIES).encode()
        # Only reservations normally change the replay map. Keep the validated
        # wire values for the intervening attempt, settlement and cleanup writes.
        if previous and previous.model.consumed_nonces == model.consumed_nonces:
            nonces, nonce_bytes = previous.nonces, previous.nonce_bytes
        else:
            nonces = model.model_dump(mode="json", include={"consumed_nonces"})["consumed_nonces"]
            nonce_bytes = len(b',"consumedNonces":') + len(_encode(nonces))
        turns = model.released_turns
        if previous and previous.model.released_turns == turns:
            rows, size, expiry = previous.releases, previous.release_bytes, previous.first_expiry
        elif previous and previous.releases and previous.model.released_turns == turns[:-1]:
            # A single removal normally appends to the window. Account for the
            # comma and new row, not another serialization of the entire array.
            last = turns[-1].model_dump(mode="json")
            rows = [*previous.releases, last]
            size = previous.release_bytes + 1 + len(_encode(last))
            assert previous.first_expiry is not None
            expiry = min(previous.first_expiry, turns[-1].until)
        else:
            rows = [turn.model_dump(mode="json") for turn in turns]
            size = len(b',"releasedTurns":') + len(_encode(rows)) if rows else 0
            expiry = min((turn.until for turn in turns), default=None)
        prepared = cls(model, core, nonces, nonce_bytes, rows, size, expiry)
        if prepared.wire_size > 128 * 1024:
            raise AuthorityUnavailable()
        return prepared

    def transition(self, candidate: TestAuthority) -> _AuthorityBody:
        # Appending a reservation, like updating a slot, releases nothing.
        # Reconcile on removal or expiry, including unordered legacy rows.
        gap = self.model.order_gap_until
        now = candidate.utc_high_water
        if (
            (self.first_expiry is None or now < self.first_expiry)
            and (gap is None or now < gap)
            and len(self.model.slots) <= len(candidate.slots)
            and all(
                a.session_id == b.session_id
                for a, b in zip(self.model.slots, candidate.slots, strict=False)
            )
        ):
            if self.releases or gap:
                candidate = candidate.model_copy(
                    update={"released_turns": self.model.released_turns, "order_gap_until": gap}
                )
        else:
            candidate = candidate.with_releases(self.model)
        return self.prepare(candidate, self)

    def document(self) -> dict[str, Any]:
        body = self.model.model_dump(mode="json", by_alias=True, exclude=_HISTORIES)
        body["consumedNonces"] = self.nonces.copy()
        if self.releases:
            body["releasedTurns"] = [row.copy() for row in self.releases]
        return body

    def matches(self, document: dict[str, Any]) -> bool:
        # Both histories have exclusively string leaves. Compare the rest as
        # bytes so that e.g. JSON true can never match generation 1.
        core = document.copy()
        if core.pop("consumedNonces", None) != self.nonces:
            return False
        if self.releases and core.pop("releasedTurns", None) != self.releases:
            return False
        return _encode(core) == self.core


@dataclass(frozen=True, slots=True)
class AuthoritySnapshot:
    etag: str
    _body: _AuthorityBody = field(repr=False)

    @staticmethod
    def _detached_slot(slot: TestSlot) -> TestSlot:
        cleanup = slot.cleanup_evidence
        if cleanup and cleanup.unconfirmed:
            cleanup = cleanup.model_copy(update={"unconfirmed": cleanup.unconfirmed.copy()})
        return slot.model_copy(
            update={"resources": slot.resources.copy(), "cleanup_evidence": cleanup}
        )

    @property
    def high_water(self) -> datetime:
        return self._body.model.utc_high_water

    @property
    def slot_owner_ids(self) -> frozenset[str]:
        return frozenset(slot.owner_id for slot in self._body.model.slots)

    @property
    def known_owner_ids(self) -> frozenset[str]:
        model = self._body.model
        return frozenset(model.owners) | self.slot_owner_ids

    def slot(self, session_id: str) -> TestSlot | None:
        slot = next(
            (slot for slot in self._body.model.slots if slot.session_id == session_id), None
        )
        return None if slot is None else self._detached_slot(slot)

    @property
    def authority(self) -> TestAuthority:
        # Validate once per store result, not on each output frame. Detach the mutable
        # collections; the rest (including the ordered predecessor tuple) is frozen.
        model = self._body.model
        return model.model_copy(
            update={
                "slots": [self._detached_slot(slot) for slot in model.slots],
                "owners": model.owners.copy(),
                "consumed_nonces": model.consumed_nonces.copy(),
            }
        )


def snapshot(
    document: Mapping[str, Any],
    previous: AuthoritySnapshot | None = None,
    *,
    written: _AuthorityBody | None = None,
) -> AuthoritySnapshot:
    etag = document.get("_etag")
    if not isinstance(etag, str) or not ETAG.fullmatch(etag) or document.get("ttl") != -1:
        # An item that could expire would silently free slots, so any other ttl is unavailable.
        raise AuthorityUnavailable()
    clean = {key: value for key, value in document.items() if key not in COSMOS_METADATA}
    if previous and previous.etag == etag and previous._body.matches(clean):
        return previous
    if written and written.matches(clean):
        return AuthoritySnapshot(etag, written)
    content = _encode(clean)
    if len(content) > 128 * 1024:
        raise AuthorityUnavailable()
    model = (
        TestAuthority.model_validate_json(content)
        if clean.get("schemaVersion") == "1.1.0"
        else TestAuthority.load(content)
    )
    return AuthoritySnapshot(etag, _AuthorityBody.prepare(model))


def unbound_live_only(slot: TestSlot) -> bool:
    """A fenced slot held only by a Live attempt that never got a provider session.

    Its start failed before GPT-Live confirmed a session and closed the socket, so no closure
    receipt can exist. Only recovery may remove such a slot without cleanup evidence.
    """
    live, capability = slot.resources["live"], slot.resources["capability"]
    return (
        slot.terminal_fence
        and live.attempted > live.settled
        and live.attempt is not None
        and live.attempt.provider_session_id is None
        and capability.attempted == capability.settled
    )


def verify_owners(current: TestAuthority, candidate: TestAuthority, writer: str | None) -> None:
    """A writer changes only its own heartbeat; others' heartbeats are only ever pruned."""
    holders = {slot.owner_id for slot in current.slots}
    for owner, seen in current.owners.items():
        updated = candidate.owners.get(owner)
        if owner == writer:
            if updated is not None and updated < seen:
                raise AuthorityConflict()
            continue
        if updated == seen:
            continue
        prunable = seen < candidate.utc_high_water - OWNER_RETENTION or (
            owner not in holders and seen < candidate.utc_high_water - OWNER_STALE
        )
        if updated is not None or not prunable:
            raise AuthorityConflict()
    if any(owner not in current.owners and owner != writer for owner in candidate.owners):
        raise AuthorityConflict()


def replaces_failed_start(kind: str, previous: ResourceProgress, updated: ResourceProgress) -> bool:
    """One write settles the failed voice attempt as unconfirmed and records the next.

    The failed one has no provider session. If an attempt was settled before, the next one is for
    another voice model, so the same model never gets a third attempt.
    """
    return (
        kind == "live"
        and previous.settled < previous.attempted
        and previous.attempt is not None
        and updated.attempt is not None
        and previous.attempt.provider_session_id is None
        and (previous.settled == 0 or updated.attempt.binding_hash != previous.attempt.binding_hash)
        and updated.settled == previous.attempted
        and (updated.settlement_ref or "").startswith(UNCONFIRMED_PREFIX)
    )


def verify_transition(
    current: TestAuthority,
    candidate: TestAuthority,
    *,
    released: frozenset[str] = frozenset(),
    writer: str | None = None,
) -> None:
    if candidate.utc_high_water < current.utc_high_water:
        raise AuthorityConflict()
    if any(
        expiry > candidate.utc_high_water and candidate.consumed_nonces.get(digest) != expiry
        for digest, expiry in current.consumed_nonces.items()
    ):
        raise AuthorityConflict()
    verify_owners(current, candidate, writer)
    incoming = {slot.session_id: slot for slot in candidate.slots}
    immutable = (
        "text_order",
        "actor_key",
        "request_id",
        "mode",
        "owner_id",
        "owner_epoch",
        "revision_id",
        "graph_hash",
        "policy_hash",
        "started_at",
        "admission_deadline_utc",
        "expires_at",
    )
    for previous in current.slots:
        updated = incoming.get(previous.session_id)
        if updated is None:
            if previous.session_id in released and unbound_live_only(previous):
                continue
            if not previous.terminal_fence or previous.cleanup_evidence is None:
                raise AuthorityConflict()
            continue
        if (
            any(getattr(updated, key) != getattr(previous, key) for key in immutable)
            or updated.auth_expires_at > previous.auth_expires_at
            or updated.generation < previous.generation
            or updated.agent_epoch < previous.agent_epoch
            or updated.attempted_through < previous.attempted_through
            or updated.attempted_through > previous.attempted_through + 1
            or updated.settled_through < previous.settled_through
            or (previous.ready_at is not None and updated.ready_at != previous.ready_at)
            or (previous.terminal_fence and not updated.terminal_fence)
            or (previous.live_ever_attempted and not updated.live_ever_attempted)
            or updated.closed_through_generation < previous.closed_through_generation
            or updated.phase not in PHASES[previous.phase]
            # Set once, on entering `ending`; the closing record never changes once written.
            or (previous.fenced_at is not None and updated.fenced_at != previous.fenced_at)
            or (previous.closing is not None and updated.closing != previous.closing)
        ):
            raise AuthorityConflict()
        if previous.terminal_fence and (
            updated.active_agent_id != previous.active_agent_id
            or updated.active_community_id != previous.active_community_id
        ):
            raise AuthorityConflict()
        # In `closing` the idle clock is frozen; only the handover to Goodbye may still move the
        # agent (R9 step 4), which also drops a late answer by its agent epoch.
        if (previous.terminal_fence or previous.phase == "closing") and (
            updated.last_user_at != previous.last_user_at
            or updated.idle_expires_at != previous.idle_expires_at
        ):
            raise AuthorityConflict()
        for kind, old_progress in previous.resources.items():
            progress = updated.resources[kind]
            if (
                progress.attempted < old_progress.attempted
                or progress.settled < old_progress.settled
            ):
                raise AuthorityConflict()
            if progress.attempted > old_progress.attempted:
                if (
                    previous.terminal_fence
                    or progress.attempted != previous.attempted_through + 1
                    or (
                        not replaces_failed_start(kind, old_progress, progress)
                        and (
                            old_progress.attempted != old_progress.settled
                            or progress.settled != old_progress.settled
                        )
                    )
                ):
                    raise AuthorityConflict()
            elif progress.attempt != old_progress.attempt:
                old_attempt, attempt = old_progress.attempt, progress.attempt
                if (
                    kind != "live"
                    or old_attempt is None
                    or attempt is None
                    or old_attempt.provider_session_id is not None
                    or attempt.provider_session_id is None
                    or attempt.model_copy(update={"provider_session_id": None}) != old_attempt
                ):
                    raise AuthorityConflict()
            if (
                progress.settled == old_progress.settled
                and progress.settlement_ref != old_progress.settlement_ref
            ):
                raise AuthorityConflict()


class TestAdmissionRepository:
    __test__ = False

    def __init__(self, *, container: ContainerPort) -> None:
        if container is None:
            raise ValueError("explicit_runtime_authority_container_required")
        self._container = container
        self._last: AuthoritySnapshot | None = None

    def _snapshot(
        self, document: Mapping[str, Any], *, written: _AuthorityBody | None = None
    ) -> AuthoritySnapshot:
        self._last = snapshot(document, self._last, written=written)
        return self._last

    @staticmethod
    def _budget(deadline: float) -> None:
        if type(deadline) not in (int, float) or not math.isfinite(deadline):
            raise AuthorityUnavailable()
        if not 0 < deadline - asyncio.get_running_loop().time() <= MAX_BUDGET_SECONDS:
            raise AuthorityUnavailable()

    async def read(self, *, deadline: float) -> AuthoritySnapshot:
        try:
            self._budget(deadline)
            async with asyncio.timeout_at(deadline):
                document = await self._container.read_item(
                    item=AUTHORITY_ID,
                    partition_key=AUTHORITY_ID,
                    initial_headers={"x-ms-consistency-level": "Strong"},
                )
                return self._snapshot(document)
        except TimeoutError:
            raise AuthorityUnavailable("state_slow") from None
        except Exception:
            raise AuthorityUnavailable() from None

    async def initialize(self, *, now: datetime, deadline: float) -> AuthoritySnapshot:
        try:
            self._budget(deadline)
            model = TestAuthority(
                id=AUTHORITY_ID,
                sessionId=AUTHORITY_ID,
                schemaVersion="1.1.0",
                utcHighWater=now,
                slots=[],
                consumedNonces={},
            )
            async with asyncio.timeout_at(deadline):
                try:
                    document = await self._container.create_item(
                        model.model_dump(mode="json", by_alias=True),
                        enable_automatic_id_generation=False,
                        retry_write=0,
                    )
                except HttpResponseError as error:
                    if error.status_code != 409:
                        raise
                    return await self.read(deadline=deadline)
                return self._snapshot(document)
        except Exception:
            raise AuthorityUnavailable() from None

    async def replace(
        self,
        current: AuthoritySnapshot,
        candidate: TestAuthority,
        *,
        deadline: float,
        released: frozenset[str] = frozenset(),
        writer: str | None = None,
    ) -> AuthoritySnapshot:
        try:
            self._budget(deadline)
            previous = current._body.model
            # Revalidate nested copies without formatting and reparsing every
            # timestamp. Release history comes only from the validated prior snapshot.
            changes = candidate.model_dump(
                exclude={"released_turns", "order_gap_until"}, warnings="error"
            )
            body = current._body.transition(TestAuthority.model_validate(changes))
            verify_transition(previous, body.model, released=released, writer=writer)
            async with asyncio.timeout_at(deadline):
                document = await self._container.replace_item(
                    item=AUTHORITY_ID,
                    body=body.document(),
                    etag=current.etag,
                    match_condition=MatchConditions.IfNotModified,
                    retry_write=0,
                )
                return self._snapshot(document, written=body)
        except AuthorityConflict:
            raise
        except HttpResponseError as error:
            if error.status_code in {404, 409, 412}:
                raise AuthorityConflict() from None
            raise AuthorityUnavailable() from None
        except Exception:
            raise AuthorityUnavailable() from None
