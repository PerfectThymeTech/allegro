# Implementation plan: one personal Console draft

**Branch**: `copilot/feature-console-v2-per-user-drafts` | **Issue**: #129 | [Specification](spec.md)

## Summary

Keep one versioned working copy across Community and Agent and Settings.
Save only the edited section. Derive counts, review and change markers from the
same comparison with the immutable base. Update against live before publishing
through the existing validator and conditional transaction. No Releases pages,
approval role, draft testing, runtime changes or activation. In the synthetic
host's in-process fixtures only, a bounded host task completes committed
attribution without readers ([FR-009](#fr-009-synthetic-attribution-recovery)).

## Technical Context

Python 3.15, Reflex, existing FastAPI management boundary, pytest and Playwright.
The first merge exercises the full owner journey only in the owned test host.
Use a local store and the existing Cosmos container double with synthetic
records, clock, revocable authority and audit sink. Reopen the same test store
across sessions; destroy it at teardown. No Azure client, real draft data,
live entitlement or retention provider, schema migration or new dependency.
Attribution recovery is one `asyncio` task on the event loop of the fixture
that starts it. One injected clock, shared with the repository's clock, drives
its schedule, timeouts and cutoff.

```mermaid
flowchart LR
  Editors[Both editors and shell] --> Guard[Current entitlement and session]
  Guard --> Draft[Owner draft service]
  Draft --> Compare[Base vs saved vs live]
  Draft -->|Admission at 24 pending| Store[Synthetic configuration partition]
  Draft --> Publish[Existing validation and publication]
  Maintenance[Default prompt maintenance] --> Publish
  Publish --> Store
  Store -->|Committed metadata only| Audit[Existing audit service]
  Store -->|Pending receipt index| Recovery[Host attribution recovery, synthetic only]
  Recovery -->|Committed metadata only| Audit
```

## Constitution Check

**Enhanced (v7 X):** prompts and settings become durable sensitive management
data. The existing Azure boundary and editor roles are constraints, not evidence
of approval. [Research](research.md) explains the choices. After design:

| Risk | Control, failure and recovery |
| --- | --- |
| Cross-owner reads, forged edits, retained sessions | Bind requests to the authenticated actor and deployment, require current entitlement and CSRF on mutations. Deny by default, clear stale displays, never return peer documents. No browser persistence. |
| Lost updates, failed publication, duplicate attempts | [Data model](data-model.md) binds the reviewed versions and commits changes with recovery metadata. Reject stale writes, reload after uncertainty and retry audit only on committed work. |
| Leakage or over-retention | Preserve private networking, managed identity, encryption, residency and audit restrictions. Enforce the absolute deadline even while physical expiry is pending. Reject unknown policy or malformed records. |
| Load and cost | One working copy per editor and bounded metadata per action. Point reads for counts; project only indexed target metadata for overlaps, scoped to the partition, with page/time limits. No polling. Bound payload and batch bytes including receipts; reject excess before writes. Treat warning lookup failure as advisory. |
| Lost attribution without readers (FR-009) | In the in-process synthetic fixtures, the host's own task retries committed metadata on a fixed schedule with bounded attempts and passes; the browser host never starts it. It never uses a session, access decision, draft content or configuration graph. Admission refuses new work at 24 pending before commit. Teardown fails the test on pending or unknown counts, then disposes. See [attribution recovery](#fr-009-synthetic-attribution-recovery) and its [threat model](#threat-model-fr-009-delta). |

### Isolation and review checkpoints

Only the test host constructs the matched editor, API and repository set.
Keep the shipped frontend export, server composition and maintenance entry
point on their existing paths, including with the v2 shell. No setting, request,
role, URL or stored marker can opt in. Never attach draft support to live
resources. A partial test binding fails before use, not back to unguarded
publication. See the [shared writer protocol](data-model.md#shared-publication-marker).
The attribution recovery task and admission cap exist only in that composition.

**Intent proposal (X–XI):** the disabled increment qualifies for consideration
because only the disposable test host can exercise it. Shipped entry points
cannot opt in and reverting the revision requires no live migration or cleanup.
The [activation handoff (#298)](https://github.com/PerfectThymeTech/allegro/issues/298)
is open under #129. It grants no approval. The three independent design reviews
below remain due before intent unless explicitly deferred with human approval
of this synthetic-only increment.
Stop if isolation or reversibility becomes uncertain or a live effect appears;
require evidence, independent review and renewed approval before proceeding.

| Independent owner | Evidence required on the resulting revision if deferred |
| --- | --- |
| Identity/security | Authoritative immediate revocation including open sessions, actor/tenant/environment isolation, denial of runtime and tester reads, no privilege expansion |
| Data/privacy | Applicable approved lifetime, deletion including overlap metadata, backup/residency treatment, audit minimization, retention and recovery |
| Management/platform | Atomicity across every writer including default prompt maintenance, marker initialization and mixed-version exclusion, rollback, bounded cost, capacity and monitoring |

The Console drafts owner keeps #298 open after merge. If deferred, each
independent owner must review the resulting design **before first activation
or any affected live operation, whichever comes first**, including live
planning, provisioning, deployment or qualification. By that same deadline,
the drafts owner must link each reviewer, exact resulting revision, decision,
non-sensitive evidence and blocker resolution in #298. Reassess on changes.

**Before merge (IX, SC-001–003/005):** the drafts owner must attach results
for the exact candidate to PR #290 or the [ledger](gates.md). T005/T009 must
prove [shared-writer safety](quickstart.md#maintenance-races) in both commit
orders. T013 must prove [disabled parity](quickstart.md#disabled-parity-matrix)
by default and in every environment through upgrade and rollback, including
invalid settings, zero extra operations and verified fixture teardown. Block
on drift, missing tests or new effects. Neither this proof nor CI, independent
code and spec reviews or publication controls (XIV–XV) can be deferred.

**Before exposure (#298 only):** the drafts owner links the parity and rollback
results, separate approval for any live binding, and evidence of conflict handling,
content-free logs and recovery without lost edits. Qualify representative reads/counts
(proposed p95 ≤300 ms), overlap query cost, partition capacity, bounded retries,
monitoring and recovery. Verify actual isolation, expiry including backups,
revocation and WCAG 2.2 AA. The environment owner separately authorizes the
exact release, environment and audience. No simulation authorizes live work.

## FR-009 synthetic attribution recovery

Design from the owner's [direction on r4998881802](https://github.com/PerfectThymeTech/allegro/pull/290#discussion_r5000020231)
and [Session 2026-12-21](spec.md#session-2026-12-21). Today, only the
committing request and the owner's own authorized reads deliver receipts. A
revoked or absent owner therefore loses attribution at the audit deadline.
This design keeps that owner path unchanged and adds a host path. Nothing here
is implemented or approved.

**Where recovery runs.** Only the in-process draft fixtures start the recovery
task and check its teardown, each on the loop that already runs its app or
partition ([answer Q4 A](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7919040581)):

- **`draft_api`** in `tests/contract/test_drafts.py` starts and stops it
  through the lifespan of the FastAPI app that the fixture itself creates, so
  it runs on the TestClient's portal loop, the loop that serves the requests and
  takes the partition's `asyncio.Lock`. The modules that reuse `draft_api`
  inherit it: `tests/integration/test_drafts.py`,
  `tests/integration/test_audit_privacy.py`,
  `tests/integration/test_configuration_publication.py` and
  `tests/integration/test_configuration_persistence.py`.
- **`draft_store`** in `tests/integration/test_drafts.py`, and the fixtures of
  the new `tests/integration/test_draft_recovery.py`, start it on the test's
  own loop. Each of those scenarios runs under one `asyncio.run`, so the
  fixture hands the scenario an async context that starts the task on entry
  and runs teardown on exit. The fixture's finalizer fails a test that
  started the task without completing teardown.
- **`draft_environments`** in `tests/conftest.py` gets no task. It builds only
  environments with a `ContainerDouble`, with no app, repository or sink, and
  non-draft tests use it too.

The browser host in `tests/editor_app.py` never starts the task. `running_configuration_editor` in
`code/tools/scripts/smoke.py` stops that host by force through `owned_process`
in `code/tools/scripts/ci.py`, so a final pass or teardown result could never
be reported. This narrows the [Session 2026-12-21](spec.md#session-2026-12-21)
decision for that one host ([answer Q5 B](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7913126359)).
The browser host still enforces admission, because admission belongs to the
partition, and keeps owner recovery on authorized reads. Its synthetic data is
in memory and ends with the process. [Testing](../../docs/testing.md#management-browser-suites)
states the same boundary.

### Parameters and invariants

| Symbol | Value | Meaning |
| --- | --- | --- |
| `P` | 300 s | Interval from one pass start to the next. Passes never overlap. |
| `C` | 24 | Enforced global capacity of pending (unacknowledged, unexpired) receipts |
| `t` | 2 s | Hard timeout for one complete attempt |
| `O` | 12 s | Per-pass allowance for scheduling delay, snapshot, ordering, alerts and cancellation |
| `B` | `C × t + O` = 60 s | Hard pass budget, overhead included |
| `G` | `P + B` = 360 s | Worst-case gap between attempts on one receipt, under S and I |
| `R_min` | 3600 s | Minimum audit retention, already enforced by `validate_retention` |

`compose_synthetic_drafts` refuses to build the task unless all three hold:

- `B = C × t + O`
- `B < P`
- `2G ≤ R_min / 2`

**Conditions.** Every timing bound below holds only while these hold:

- **S, scheduling:** the host runs, and pass overhead stays within `O`.
- **I, index:** the pending-receipt index is readable at each snapshot.
- **A, availability:** for delivery bounds only, each complete attempt
  finishes within `t`: its receipt read, publication metadata read, append
  and acknowledgement together.

**One clock.** `compose_synthetic_drafts` injects one clock with `now`,
`sleep` and `timeout`, and its `now` is the clock the repository already uses
for deadlines ([answer Q6 A](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7919040581)).
The schedule, the pass and attempt timeouts, the start rule and the
store's cutoff all read that one clock, and every bound below assumes it. In
the fixtures it is manual: advancing it moves `Environment.now` and wakes the
sleeps and timeouts that have come due, so regressions 2, 3, 11 and 13 run in
clock time, not real time, with no new dependency. Nothing in the task reads
loop time.

**Cutoff.** [`remaining_ttl`](../../code/management/management_app/services/audit.py)
rejects a receipt once `int(now) >= int(deadline)`, so the store's effective
cutoff is `floor(deadline)`, up to 1 s before the raw deadline. An attempt
starts only when `floor(deadline) − now ≥ t`. Since the attempt is cut off at
`t` on the same clock, every call it completes lands before the cutoff.

### Mechanism

1. **Schedule.** One task per in-process host. It runs a pass at host start (`T0`), then
   one at each `T0 + kP` on the injected clock. The first pass does not block
   readiness. Each pass runs under the clock's `timeout(B)`. A pass that
   reaches `B` is cut off and emits `overrun`. A tick that arrives while a
   pass is still running is skipped, which also emits `overrun`.
2. **Snapshot.** Read at most `C` pending operation IDs across owners from the
   partition's pending index, ordered by `(audit_deadline, operation_id)`.
   - The index holds metadata only: an operation ID and a deadline per owner
     digest. Entries past their deadline are pruned under the batch lock,
     because `command()` already rejects such receipts.
   - If the snapshot fails, emit `unavailable` and end the pass.
3. **Attempt.** Take each snapshotted receipt in order. Start an attempt only
   when `floor(deadline) − now ≥ t`. Each attempt runs under the clock's
   `timeout(t)`, which bounds all of its steps together:
   1. A host-scoped receipt read checks the record's ID, operation, outcome,
      retention and deadline, exactly as `command()` does. It also binds the
      receipt to its owner and actor, as the owner path does, with no request
      scope ([answer Q1 A](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7919040581)):
      `stored.owner` must equal [`owner_key`](../../code/management/management_app/adapters/draft_repository.py)
      of the host's environment reference, the host's tenant and
      `receipt.actor_ref`, and the snapshotted index entry's owner digest must
      equal `stored.owner`. A mismatch emits `conflict` without
      acknowledging.
   2. For a publish, a host-only metadata read on the `SyntheticPartition`
      returns only the committed revision's `id`, `createdAt` and
      `createdBy`, which is all the [publish record](../../code/management/management_app/services/audit.py)
      uses. Unlike today's `read_revision`, it never fetches or validates a
      configuration graph. It fails closed: a non-revision ID, a missing
      revision or a malformed field yields no metadata, and the attempt emits
      `conflict` without acknowledging, as the owner path does today.
   3. Append to the audit sink as create-or-read with an exact identity
      match.
   4. Acknowledge conditionally on the receipt's ETag. If that precondition
      fails, reread the receipt: one that is now acknowledged counts as
      delivered.
4. **Continue.** A timeout, store error or `conflict` is counted, and the pass
   moves on to the next receipt. One failure never ends a pass or starves
   later receipts. Receipts committed after the snapshot wait for the next
   pass.
5. **At risk.** Emit one `at_risk` alert per pass, carrying a count, when any
   snapshotted receipt has less than `2G` (720 s) left. At least two snapshots
   fall inside that window.

A receipt counts as **delivered** only when its whole attempt completes within
`t`. An append whose acknowledgement fails or times out remains pending, and
the next attempt reads the exact record and acknowledges it, with no second
record. The host task never calls `access` or `recheck` and never reads a draft
item, owner marker or view. It never extends a session or a TTL: the
acknowledgement keeps the remaining TTL from the original deadline.

Owner recovery on authorized reads stays as it is today: at most eight of the
owner's own receipts, within one second. User reads gain no cross-owner work.

### Admission and idempotency

Admission is one pre-commit check, a shared helper on `SyntheticPartition`
that runs inside the batch lock. Every `_batch` implementation calls it after
its preconditions pass and before it writes. That includes the partition's own
and the `ContainerDouble` override in
[the persistence tests](../../code/management/tests/integration/test_configuration_persistence.py),
so every test store enforces the same cap. It applies only to a batch that
creates a new `draft-command-v1-` receipt.

- **At capacity:** when unexpired pending receipts already number `C` or more,
  the batch raises a dedicated, typed capacity error before any write. The API
  maps that error to the existing 503 problem, `configuration_unavailable`,
  because the drafts API shares configuration's error codes. Each refused
  mutation emits exactly one `overload` alert, with no count, owner or
  operation.
- **Publish keeps the type:** the publish wrapper in
  [configuration_repository.py](../../code/management/management_app/adapters/configuration_repository.py)
  turns other batch failures into `configuration_store_unavailable`, but it
  re-raises the capacity error unchanged.
- **The draft handlers keep it too** ([answer Q2 A](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7919040581)):
  in [draft_repository.py](../../code/management/management_app/adapters/draft_repository.py),
  the publish handler that catches `RuntimeError` and the commit handler
  that catches `OSError` and `RuntimeError` both re-raise the capacity error
  before they recheck or reconcile. A refused save, discard, update or
  publish is therefore counted as `overload` exactly once, never as an
  uncertain commit, a `draft_receipt_unavailable` 503 or a `DraftConflict`.
- **The count never exceeds 24**, since it is checked and incremented under
  the same lock.
- **Precondition failures keep today's 409 outcome.** A retry of a committed
  action is never refused for capacity and never applied twice:
  - after an uncertain commit, in-request reconciliation by operation ID
    returns the committed outcome;
  - a stale client retry fails on its rotated version or its existing receipt
    ID, so it gets today's 409 and reloads the committed state.
- **Paths that bypass admission:** reconciliation, owner recovery and host
  recovery only read and acknowledge, so admission never applies to them.
- **Global effect.** The limit is global by design: during an outage, one
  owner's backlog refuses every owner's new mutations. This is a known
  trade-off pending the [security review](#security-review-before-approval-not-deferred)
  and approval, not an accepted risk.
- **What editors see:** both editors and the review dialog show one message
  for any draft 503, for example "Temporarily unavailable. Reload to check
  saved changes, then try again." It stays true for a refusal and for an
  uncertain commit, and reveals nothing about capacity. Only the text changes.

Every path converges on one record and one acknowledgement, through
create-or-read with an exact match and the ETag-conditional acknowledgement.
This covers the owner path, a concurrent pass, and two hosts on one partition.
A mismatch emits `conflict` and is never acknowledged.

### Guarantees and limits

**Under S and I, with no readers and independent of sink availability:**

- Each pending receipt is attempted at least every 360 s.
- It is attempted at least nine times before a 3600 s deadline, since
  `floor((3600 − 1 − 2) / 360)` = 9: the store's cutoff can come 1 s early,
  and the last attempt must start `t` before it.
- No attempt starts unless `floor(deadline) − now ≥ t`, so none runs past the
  store's cutoff.

**Under S, I and A:** for a receipt that never yields `conflict`, an attempt
completes on it within any window `[a, a + 360 s]` that starts after its
commit and satisfies `a + 360 s ≤ floor(deadline) − t`. The receipt is
therefore delivered by `a + 360 s` ([answer Q7 A](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7919040581)).
A receipt that conflicts is never delivered and stays pending until its
deadline, as today.

**Unconditionally:**

- At most 24 receipts are pending.
- There is at most one audit record per operation.
- A revoked session is never used.

**Not guaranteed:**

- Delivery through a sink or partition failure that lasts until the deadline.
- Any timing bound while S or I fails. These failures surface as `overrun` or
  `unavailable` instead.
- Attempts while no host runs. Receipts that expire then are lost without an
  alert.
- Alerts reaching anyone beyond the host's telemetry sink.
- Any proof after deletion: `at_risk` and `unavailable` are the final evidence,
  and no loss is claimed or disproved.

### Teardown and rollback

Teardown runs three bounded steps, at most 2 + 60 + 2 = 64 s in total on the
injected clock:

1. Cancel the periodic task, waiting at most `t` for an in-flight attempt.
2. Run one final pass, bounded by `B`.
3. Read the pending count, bounded by `t`.

Act on the result:

- **Zero:** emit `teardown_clean` as a success event.
- **Above zero:** emit `teardown_pending` with the count.
- **Unreadable:** emit `teardown_unknown`.

Dispose of the partition and sink in a `finally` block, then compare the
outcome with the test's expectation. No task outlives the host.

- **In-process fixtures** run this teardown and fail their own finalizer:
  `draft_api` at lifespan shutdown on the portal loop, and `draft_store` and
  the recovery fixtures when the scenario leaves its async context.
- **Expected outcome** ([answer Q5 A](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7919040581)):
  a test that deliberately leaves a receipt pending or undeliverable carries
  the `teardown_pending` marker, registered in
  `code/management/pyproject.toml` because markers are strict. Such a test
  fails unless the outcome is `teardown_pending`. Every other test fails
  unless the outcome is `teardown_clean`. `teardown_unknown` always fails.
  This covers, for example, the publication test that ends with the sink
  offline, and the `malformed` and `foreign` faults in
  `test_audit_privacy.py`, which stay in `conflict` until their deadline.
  Nothing is suppressed, and data is disposed of in every case.
- **The browser host** has no recovery task and no teardown result, because
  it [never starts the task](#fr-009-synthetic-attribution-recovery). The
  harness stops it by force, and its in-memory data ends with the process.

To roll back, remove the task, the admission check and the fixture start and
stop. Behavior returns to owner-only recovery. Records already written stay
valid, and no migration is needed.

`observability.draft_alert` keeps its existing reasons, `pending`, `backlog`,
`conflict` and `denied`, and gains these fixed reasons:

- failures: `overload` (one per refused mutation), `overrun`, `at_risk`,
  `unavailable`, `teardown_pending` and `teardown_unknown`;
- success: `teardown_clean`.

The only data an alert may carry is a count from 0 to 24. Per-receipt
`pending` and `conflict` alerts keep today's random correlation ID. Pass-level
alerts carry none.

### Threat model (FR-009 delta)

| Threat | Control | Residual risk and review focus |
| --- | --- | --- |
| Elevation through the host task, which skips `access` | Only `compose_synthetic_drafts` builds it. It takes no request input and exposes no route. It reads receipts and, for a publish, only a revision's `id`, `createdAt` and `createdBy` through a host-only read that fails closed. It only appends and acknowledges committed metadata, and never reads a configuration graph or writes a draft, revision or marker. | Confirm that no request, setting or live entry point can reach or start the task, and that the metadata read returns nothing else |
| Disclosure through the cross-owner index snapshot | Host-only. The index holds operation IDs and deadlines; owner digests never leave storage. Never returned to users. | Confirm that user responses keep their shape and owner data, excluding the fresh `operation` value |
| Disclosure through the capacity refusal | It reveals one bit, "store at capacity", through the generic 503 shared with every other unavailability. No count, owner or operation is disclosed. | The bit is inherent to a global limit. Review whether timing reveals more. |
| One owner's backlog denying everyone's new work | Global admission applies to the synthetic host only, as decided in [Session 2026-12-21](spec.md#session-2026-12-21). It is bounded by sink recovery, alerted by `overload`, and never refuses a retry of a committed action. | An availability risk, not a confidentiality one: a known trade-off pending this review and approval |
| Tampered, forged or duplicate receipts | Outbox records are written only by the guarded batch, together with their mutation. The host revalidates identity and deadline, and binds each receipt to its owner and actor exactly as the owner path does: `stored.owner` must equal `owner_key` of the host's environment, the host's tenant and the receipt's actor, and the index entry's owner digest must match. A mismatch emits `conflict` and is never acknowledged. The sink uses create-or-read with an exact match; a mismatch is never acknowledged. Acknowledgement is ETag-conditional. | Review the host-side identity binding |
| A revived or extended session | Recovery never uses, revalidates or extends a session or entitlement. The revoked owner still gets 401 or 403. | None expected |
| Retention breach | No TTL renewal, no attempt unless `floor(deadline) − now ≥ t`, and expired receipts are not counted. | None expected |
| Resource exhaustion | One task, a hard pass budget `B`, at most 24 attempts, skipped overlapping ticks, a 64 s teardown, and no orphaned task. | Event-loop stalls are surfaced, not bounded |
| Leaks through telemetry | Fixed reason codes and a bounded count only. Never content, actor, owner or operation. | Verified by regression test 12 |
| Exposure in live composition | `SyntheticPartition` exists only in the owned fixtures. Shipped composition never builds the task or the cap. | Verified by regression test 12 and the disabled-parity matrix |

### Security review before approval (not deferred)

An independent security reviewer must review this FR-009 delta before
implementation is approved. The reviewer must not be the implementing agent.

- **Scope:** the exact revision of the specification, plan and tasks.
- **Questions to answer:**
  - the host task's authority and isolation;
  - the cross-owner index snapshot;
  - the host-only revision metadata read and its fail-closed cases;
  - the global admission side channel and denial of service;
  - the host-side identity binding;
  - content-free alerts;
  - exclusion from live composition.
- **Record** the reviewer, revision, decision and any blocker resolutions on
  PR #290 or in the [ledger](gates.md).
- **Changes:** a design change requested by the review reopens the gates.

The deferral of the three overall design reviews to [#298](https://github.com/PerfectThymeTech/allegro/issues/298)
does not cover this delta. Those reviews stay due as recorded above.

### Documentation and runbook changes (planned)

Each behavior task ships its own documentation in the same push, so no push
leaves an alert without a runbook row ([answer Q1 A](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7913126359)).

- **T017, admission:**
  - [Security](../../docs/security.md#personal-draft-isolation): the global
    capacity refusal, its one-bit disclosure and its availability trade-off,
    citing the recorded security review decision and its reference. Phase 8
    starts only after that decision, so the shipped docs state it; "pending"
    stays only in this plan, research.md and the threat model
    ([answer Q8 A](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7919040581));
  - [Configuration guide](../../docs/configuration-guide.md#personal-drafts-in-the-disposable-host):
    "temporarily unavailable" means reload, then retry later; committed work
    is kept;
  - [Runbook](../../docs/runbooks/configuration-updates.md#personal-draft-recovery):
    an `overload` row.
- **T018, host recovery:**
  - Security: the host recovery privilege boundary, its identity binding,
    metadata-only snapshots and revision reads, content-free alerts, and a
    summary of the threat model above with its diagram;
  - Runbook: rows for `overrun`, `at_risk` and `unavailable`, and for
    `teardown_clean`, `teardown_pending` and `teardown_unknown`
    ([answer F5 A](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7917280370)).
    Each row says the recovery task emits it once a fixture starts the task.
- **T019, fixture start and teardown** ([answer Q3 A](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7919040581)):
  - Runbook: say that the in-process synthetic fixtures run their own bounded
    recovery, instead of "no runtime recovery job", and that no live job
    exists; rewrite the `pending` and `backlog` row so that it no longer
    depends on the owner reloading; add the teardown contract, the
    `teardown_pending` marker and the rollback steps;
  - [Testing](../../docs/testing.md#management-browser-suites): which fixtures
    run recovery, on which loop, and fail on an unexpected or unknown
    teardown, how a test declares `teardown_pending`, and that the browser
    host never starts recovery.
- **T021:** a final check that every link and fragment resolves and every
  diagram renders.

### Test plan

All tests use synthetic records and the injected manual clock, which drives
the schedule, the timeouts and the cutoff together. Write them first and confirm
that each one fails before its implementation.

| # | Case | Assertion |
| --- | --- | --- |
| 1 | No readers, revoked owner | A receipt committed during an outage is delivered, attributed to its owner, once the sink recovers 400 s before the deadline. The old session still gets 401 or 403, and no draft or marker is read. |
| 2 | All attempts time out | 24 stalled receipts get exactly 24 attempts, and the pass ends within 60 s. The next pass starts at 300 s. |
| 3 | Pass overrun | Stalled attempts plus scheduling overhead push the pass total past `B`: the pass is cut at `B` and emits `overrun`. The next tick stays on schedule. |
| 4 | Poisoned head | The first receipt conflicts and is never acknowledged; the other 23 are delivered in the same pass. Conflicts include a receipt whose `stored.owner` differs from `owner_key` of the host's environment, the host's tenant and its `actor_ref`, and one whose index entry's owner digest differs from `stored.owner`. |
| 5 | Partial attempt | The append succeeds and the acknowledgement times out: the receipt is not delivered. The next pass acknowledges it without writing a second record. |
| 6 | Admission at capacity | With 24 pending, a new save, discard, update or publish from another owner gets 503 and exactly one `overload`, with no writes, against both `SyntheticPartition` and `ContainerDouble`. End to end through the API, each refusal keeps its typed error through the publish wrapper and both `draft_repository.py` handlers: no recheck, no reconciliation, no `draft_receipt_unavailable` and no 409. A retry of a committed action is never refused for capacity: reconciliation returns its result, and a stale client retry keeps its 409. After one delivery, a new mutation succeeds. |
| 7 | Restart with a full backlog | A new host attempts all 24 receipts in its first pass, at `T0`, without blocking readiness. |
| 8 | Outage for the whole window | No attempt starts after `floor(deadline) − t`. With the index up, `at_risk` fires in the last 720 s; with it down, each failed snapshot emits `unavailable`. No TTL is renewed and nothing is claimed after deletion. |
| 9 | Deadline edge | With less than `t` left before `floor(deadline)`, no attempt starts, including when the raw deadline still leaves `t`. An attempt started with exactly `t` left completes, and its acknowledgement is accepted. A host-recovered publish fetches no configuration graph, and a malformed revision yields `conflict` without acknowledgement. A receipt committed before `a` is delivered by `a + 360 s` when `a + 360 s = floor(deadline) − t`, the latest window the guarantee covers. |
| 10 | Concurrency | Both hosts share one partition and one audit sink on one event loop. A pass that runs concurrently with owner recovery, or with the other host's pass, produces one record and one acknowledgement. |
| 11 | Teardown | Sink up: `teardown_clean`. Sink down: `teardown_pending`, and the test fails unless it carries the `teardown_pending` marker. A marked test that tears down clean also fails. Index down: `teardown_unknown`, and the test fails, marker or not. The data is disposed of in every case, within 64 s of clock time, in `draft_api` on the portal loop and in `draft_store` on the scenario's loop. |
| 12 | Isolation and live parity | User reads do no cross-owner work. Their responses keep the same shape and owner data, excluding the fresh `operation` value. Alerts contain no content, actor or owner. Live composition has no task and no cap. The invariants are enforced, and the disabled-parity matrix still passes. |
| 13 | Per-receipt timing | On the manual clock, with the sink down for the whole 3600 s window, every receipt records at least nine attempts, no gap above 360 s and no attempt after its cutoff. |

The editor message for a draft 503 is covered by state tests for save, update,
publish and discard, alongside regression 6.

## Project Structure

Under `code/management/management_app/`, put the [contract](contracts/drafts.md)
in `api/`, comparison and commands in `services/`, conditional writes in
`adapters/`, and reuse `state/`, `components/frame.py` and shared controls.
FR-009 recovery is split as follows:

- the host task goes in `services/draft_recovery.py`;
- the deadline-ordered index, the shared admission check and the host-only
  revision metadata read go in the synthetic partition;
- `compose_synthetic_drafts` builds the task with the injected clock and
  returns it unstarted. `draft_api` starts and stops it through its own app's
  lifespan, and `draft_store` and the recovery fixtures run it inside the
  scenario's loop. The browser host in `tests/editor_app.py` also calls
  `compose_synthetic_drafts`, so nothing in the builder starts the task.

Exercise through `code/management/tests/` and document editing, boundaries
and recovery in `docs/` alongside implementation.
