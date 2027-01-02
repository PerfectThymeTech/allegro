"""Release of test slots whose test failed or whose owner is gone: the sweep and its manual form.

The runtime sweeps the authority every 5 s on every replica (`TestAdmissionService.sweep`) with
the rules here, so a failed test frees its slot within 30 s without an operator:

- a slot fenced at least 20 s ago (its own close should have released it within 10 s);
- an unfenced slot whose owner's heartbeat is at least 20 s old (a restart, deployment or crash);
  the sweep fences it first. A slot of the sweeping owner itself is never treated as orphaned,
  unless its session ended locally 20 s ago and the fence never reached the store.

A release settles every model or Live attempt that is still open with a `released-unconfirmed-`
reference: GPT-Live closes a session whose socket closed, and a model request cannot outlive its
cap. The slot then carries cleanup evidence of the kind its history allows (`released_unconfirmed`
names what was not confirmed) and is removed in a second write, so the store's evidence rules
hold. A slot with an open capability attempt is left alone: a tool call cannot be cancelled.

`python -m caller_runtime.recovery [--apply]` stays for operators. It applies the same rules plus
the old one (fenced and expired at least 5 minutes ago). After feature 008 it should find
nothing: a slot it finds is a defect to report (`docs/runbooks/scaling.md`). It never creates or
deletes the authority item; a rollback deletes it by hand (`docs/runbooks/scaling.md`). Preview
mode, the default, lists the candidates and writes nothing.

Run inside the runtime container, where the managed identity can reach the private store:
`python -m caller_runtime.recovery` (preview) or `python -m caller_runtime.recovery --apply`.
"""

import argparse
import asyncio
import sys
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Final, Literal
from uuid import uuid4

from caller_runtime.adapters.admission_repository import (
    OWNER_STALE,
    AuthorityConflict,
    AuthoritySnapshot,
    TestAdmissionRepository,
)
from caller_runtime.domain.configuration import encoded
from caller_runtime.domain.conversation import (
    UNCONFIRMED_PREFIX,
    CleanupEvidence,
    Mode,
    TestAuthority,
    TestSlot,
    cleanup_kind,
    unconfirmed_kinds,
    utc,
)

GRACE: Final = timedelta(minutes=5)
FENCED_RELEASE: Final = timedelta(seconds=20)
RECOVERY_PREFIX: Final = "recovery-"
SweptBy = Literal["sweep_fenced", "sweep_owner"]
Replace = Callable[..., Awaitable[AuthoritySnapshot]]


@dataclass(frozen=True, slots=True)
class Candidate:
    by: SweptBy
    # When the failure happened as far as the store knows: the fence or the last heartbeat.
    failed_at: datetime


@dataclass(frozen=True, slots=True)
class Released:
    session_id: str
    mode: Mode
    by: SweptBy
    # What the release settled without the provider's confirmation: `live`, `model` or both.
    unconfirmed: tuple[str, ...]
    failed_at: datetime


def candidates(
    authority: TestAuthority,
    now: datetime,
    *,
    alive: str | None = None,
    manual: bool = False,
    ended: Mapping[str, datetime] | None = None,
) -> dict[str, Candidate]:
    """The slots a sweep releases; `alive` is the sweeping owner, never treated as gone.

    `ended` holds the sessions of the sweeping owner that ended locally and when: if the store
    was unavailable while they closed, their fence never reached it.
    """
    now = utc(now)
    found: dict[str, Candidate] = {}
    for slot in authority.slots:
        capability = slot.resources["capability"]
        if capability.attempted > capability.settled:
            continue
        if slot.terminal_fence:
            fenced = slot.fenced_at or authority.utc_high_water
            expired = min(slot.expires_at, slot.auth_expires_at, slot.idle_expires_at) + GRACE
            if now - fenced >= FENCED_RELEASE or (manual and now >= expired):
                found[slot.session_id] = Candidate("sweep_fenced", fenced)
        elif slot.owner_id != alive:
            seen = authority.owners.get(slot.owner_id)
            if seen is None or now - seen >= OWNER_STALE:
                found[slot.session_id] = Candidate("sweep_owner", seen or slot.started_at)
        elif ended is not None and slot.session_id in ended:
            if now - ended[slot.session_id] >= FENCED_RELEASE:
                found[slot.session_id] = Candidate("sweep_fenced", ended[slot.session_id])
    return found


def step(slot: TestSlot, now: datetime) -> dict[str, Any] | None:
    """The slot one step closer to removal, or None when it already carries evidence."""
    if slot.cleanup_evidence is not None:
        return None
    document = slot.model_dump(mode="json", by_alias=True)
    if not slot.terminal_fence:
        document.update(
            phase="ending",
            terminalFence=True,
            fencedAt=now.isoformat(),
            generation=min(slot.generation + 1, 2**32 - 1),
        )
        return document
    reference = "settled-" + uuid4().hex
    for kind in ("model", "live"):
        progress = slot.resources[kind]
        if progress.attempted > progress.settled:
            reference = UNCONFIRMED_PREFIX + uuid4().hex
            document["resources"][kind].update(settled=progress.attempted, settlementRef=reference)
    document["settledThrough"] = slot.attempted_through
    settled = TestSlot.model_validate_json(encoded(document))
    kind = cleanup_kind(settled)
    unconfirmed = unconfirmed_kinds(settled)
    evidence = CleanupEvidence(
        kind=kind,
        sessionId=settled.session_id,
        mode=settled.mode,
        ownerId=settled.owner_id,
        ownerEpoch=settled.owner_epoch,
        attemptWatermark=settled.attempted_through,
        observedAt=now,
        disposalRef=RECOVERY_PREFIX + uuid4().hex,
        settlementRef=reference if settled.attempted_through else None,
        closure=settled.closure_receipt
        if settled.live_ever_attempted and "live" not in unconfirmed
        else None,
        unconfirmed=unconfirmed if kind == "released_unconfirmed" else None,
    )
    document.update(
        phase="cleanup_pending", cleanupEvidence=evidence.model_dump(mode="json", by_alias=True)
    )
    return document


async def release(
    repository: TestAdmissionRepository,
    replace: Replace,
    *,
    now: datetime,
    chosen: dict[str, Candidate],
) -> list[Released]:
    """Fence, settle and remove the chosen slots; ETag-conditioned, up to 4 conflicts."""
    now = utc(now)
    pending = dict(chosen)
    released: list[Released] = []
    conflicts = 0
    current: AuthoritySnapshot | None = None
    # Fence, evidence and removal: three writes per slot at most, plus the conflicts.
    for _write in range(3 + 4):
        if not pending:
            break
        if current is None:
            current = await repository.read(deadline=asyncio.get_running_loop().time() + 10)
        authority = current.authority
        present = {slot.session_id: slot for slot in authority.slots if slot.session_id in pending}
        # A slot already gone was released by its owner or another replica.
        pending = {key: value for key, value in pending.items() if key in present}
        if not pending:
            break
        stamp = max(now, authority.utc_high_water)
        document = authority.model_dump(mode="json", by_alias=True)
        document["utcHighWater"] = stamp.isoformat()
        changes = {session_id: step(slot, stamp) for session_id, slot in present.items()}
        removing = all(change is None for change in changes.values())
        if removing:
            document["slots"] = [
                entry for entry in document["slots"] if entry["sessionId"] not in present
            ]
        else:
            document["slots"] = [
                changes.get(entry["sessionId"]) or entry for entry in document["slots"]
            ]
        try:
            # The result of a write is the state that the next step starts from.
            current = await replace(
                current,
                TestAuthority.model_validate_json(encoded(document)),
                deadline=asyncio.get_running_loop().time() + 10,
            )
        except AuthorityConflict:
            conflicts += 1
            if conflicts >= 4:
                raise
            current = None
            continue
        if removing:
            for session_id, slot in present.items():
                released.append(
                    Released(
                        session_id=session_id,
                        mode=slot.mode,
                        by=pending[session_id].by,
                        unconfirmed=tuple(unconfirmed_kinds(slot)),
                        failed_at=pending[session_id].failed_at,
                    )
                )
            break
    return released


async def release_stuck_slots(
    repository: TestAdmissionRepository, *, now: datetime, apply: bool
) -> list[str]:
    """Return the session ids that match; with `apply`, release them (idempotent)."""
    current = await repository.read(deadline=asyncio.get_running_loop().time() + 10)
    chosen = candidates(current.authority, now, manual=True)
    if not apply or not chosen:
        return list(chosen)
    released = await release(repository, repository.replace, now=now, chosen=chosen)
    return [item.session_id for item in released]


async def _main(apply: bool) -> int:
    from caller_runtime.adapters.azure_clients import AzureClients
    from caller_runtime.settings import Settings

    clients = AzureClients(Settings().live())
    try:
        repository = TestAdmissionRepository(container=await clients.container("call-sessions"))
        released = await release_stuck_slots(repository, now=datetime.now(UTC), apply=apply)
    finally:
        await clients.close()
    action = "released" if apply else "would release"
    print(f"{action} {len(released)} slot(s): {', '.join(released) or '-'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m caller_runtime.recovery")
    parser.add_argument(
        "--apply", action="store_true", help="release the listed slots (default: preview only)"
    )
    arguments = parser.parse_args(argv)
    return asyncio.run(_main(arguments.apply))


if __name__ == "__main__":
    sys.exit(main())
