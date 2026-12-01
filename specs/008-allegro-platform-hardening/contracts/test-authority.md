# Contract: Test authority and slot release

**Owner**: runtime `domain/conversation.py`, `services/admission.py`, `adapters/admission_repository.py`, `recovery.py`, `composition.py`. Documented in `docs/runbooks/scaling.md` and `docs/conversation-endpoints.md`.

The stored shape is in [data-model.md](../data-model.md). This contract states the operations and the guarantees.

## Operations (`TestAdmissionService`)

| Operation | Change | Effect |
|-----------|--------|--------|
| `renew_idle(session, now)` | **new** (replaces the voice use of `user_activity`; text keeps `user_activity`) | Sets `lastUserAt = now`. Refused in `closing`, `ending` or `cleanup_pending`. |
| `heartbeat(now)` | **new** | Writes `owners[ownerId] = now` and prunes entries older than 1 hour. Called every 10 s while this owner holds a slot. |
| `begin_closing(session, reason, closeBy)` | **new** | `active` → `closing` with the `closing` object. Refused unless the slot is `active` and not past its deadlines. |
| `fence_for_cleanup(session)` | **extended** | Also sets `fencedAt` |
| `release(session, evidence)` | **extended** | Accepts `released_unconfirmed` evidence after local disposal |
| `sweep(now)` | **new**, every 5 s on every replica (was `release_live_slots` every 60 s) | Releases (a) slots fenced ≥ 20 s ago and (b) slots whose owner's heartbeat is ≥ 20 s old (it fences them first). Uses the recovery settlement rules with the `released_unconfirmed` kind. Never touches a slot whose owner was seen in the last 20 s and that is not fenced. |

All writes stay ETag-conditioned, with up to 4 attempts on conflict, as today.

## Guarantees

| ID | Guarantee | Verified by |
|----|-----------|-------------|
| G1 | A test that ends because of a failure of any kind has its slot removed from the authority within 30 s of the failure (FR-015, SC-001). | `tests/integration/test_slot_release_failures.py` (one case per failure kind, both modalities, with a fake clock) |
| G2 | GPT-Live or model resources that could not be confirmed are closed or cancelled locally before release, and the release records which ones (FR-016). | `tests/unit/test_admission.py` (`released_unconfirmed` cases) |
| G3 | A released session cannot write to the authority again; its writes fail with `session_stale` (FR-018). | `tests/unit/test_admission.py` |
| G4 | The concurrency limits are unchanged: one slot per manager, at most 5 slots (FR-018). | existing admission tests |
| G5 | A replica never sweeps a slot whose owner is alive and that is not fenced. | `tests/unit/test_recovery.py` |
| G6 | `closing` never outlives `closeBy`, and `closeBy` never passes `expiresAt` (FR-020). | `tests/unit/test_conversation_slot.py` (domain invariants) |

## Manual recovery

`python -m caller_runtime.recovery [--apply]` stays for operators. It applies the sweep rules plus the old rule (fenced and expired at least 5 minutes ago). After this feature it should find nothing; finding a slot is a defect to report (`docs/runbooks/scaling.md`).

## Rollback

An older runtime cannot read authority 1.1.0. To roll the runtime back:

1. **Preconditions**: no test is active. In the portal (below), the item's `slots` list is empty.
2. **Manual step** (Azure portal): Cosmos DB account of the environment → Data Explorer → the authority container → the item with id and partition key `browser-test-authority-v1` → Delete.
3. **Deploy** the older runtime image. It recreates the item empty at start (`initialize`).
4. **Verify**: start one voice and one text test.

- **Owner**: the platform owner.
- **Runbook**: documented in `docs/runbooks/scaling.md`.
- **Constitution**: this manual data-plane step is allowed by the Principle VIII paragraph of constitution 2.3.0 (research R15), which is adopted before implementation.

## Compatibility

- The runtime reads authority 1.0.0 and 1.1.0 and writes 1.1.0. A runtime from before this feature cannot read 1.1.0, so the runtime is deployed with no test active (research R15), and a rollback uses the manual step above. The single-revision container app replaces the old replica in one step.
- Management does not read the authority.
