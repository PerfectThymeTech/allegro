---
feature: 129-per-user-drafts
gate: analyze
round: 6
status: open
---

# Open questions: analyze round 6

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: A, Q3: B`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in ten words or fewer. Write `accept Qn: <reason>` to accept a
LOW or MEDIUM finding as a known risk.

Pass 6 analyzed the FR-009 design-only revision at
[db91e20c](https://github.com/PerfectThymeTech/allegro/commit/db91e20cceab9c1c72ac872c2d1eae597e26a806),
after your pass 5 answers were applied. It found two HIGH and four MEDIUM
problems, each checked against today's code. They concern how the pass 5
answers on fixtures, teardown and the clock (Q4, Q5 and Q6) meet the existing
tests, not the answers themselves. Numbers and terms agree across every
artifact. Nothing is implemented.

- **After you answer,** the agent applies your choices and runs pass 7.
- **Once a pass is clean,** the [independent security review](plan.md#security-review-before-approval-not-deferred)
  of the FR-009 delta is recorded at that exact revision, and only then is the
  approval question asked.
- **These answers are not approval.**

## Q1: Recovery passes in `draft_api` while other loops use the partition

**Question:** Should `draft_api` run periodic recovery passes at all, given that other threads and loops use the same partition during its tests? (F1, HIGH)

Why it matters: the partition's locks work on one event loop only, so a
background pass can corrupt the synthetic store or hang a test, and existing
assertions would depend on thread timing.

- **The plan says:** `draft_api` runs the task on the TestClient's portal loop,
  "the loop that serves the requests and takes the partition's `asyncio.Lock`"
  ([Where recovery runs](plan.md#fr-009-synthetic-attribution-recovery)).
  Regression 10 assumes one event loop.
- **The code says:** `SyntheticPartition.setup` and `_lock` are `asyncio.Lock`
  ([configuration_repository.py](../../code/management/management_app/adapters/configuration_repository.py),
  `execute_item_batch` takes `_lock`). Tests on `draft_api` also publish
  through `asyncio.run` on the main thread
  ([test_drafts.py](../../code/management/tests/integration/test_drafts.py),
  `advance`, `rename` and `remove_community`), and `reopen()` opens a second
  TestClient, so a second portal loop, on the same partition.
- **The risk:** `asyncio.Lock` is neither thread-safe nor usable across loops.
  A contended lock raises "bound to a different event loop" or never wakes its
  waiter, and `_batch` can lose an update. Tests that advance the clock by 300 s
  or more (the restart test, the authorized-read cleanup test and the fresh
  regrant test) would see a background pass deliver receipts that their
  assertions expect to stay pending or to be delivered by the owner read.

**Recommended:** Option A: no concurrency, and periodic behavior is still proven on one loop.

| Option | Description |
| --- | --- |
| A | `draft_api` runs no startup or periodic pass. Its lifespan shutdown runs only the final pass and the count, on the portal loop, after every client has closed. `reopen()` starts no task. The startup, periodic and fairness regressions run only in `test_draft_recovery.py`, on one loop. The plan records this as a narrowing for one fixture, as Q5 B did for the browser host. |
| B | Keep the periodic task in `draft_api`. Make partition exclusion thread-safe (a `threading.Lock` around the synchronous batch section, and a `setup` lock not bound to a loop), and add the timing-dependent tests above to T019 with explicit rewrites. |
| C | Keep the periodic task, and move every main-thread `asyncio.run` and every `reopen` request onto `client.portal`, so one loop serves everything. |
| Short | Your own resolution (10 words or fewer) |

## Q2: Who advances the manual clock during teardown

**Question:** How does teardown stay bounded when nothing advances the manual clock? (F2, HIGH)

Why it matters: a teardown that waits on the manual clock can hang the test
run instead of failing it.

- **The plan says:** teardown takes at most 64 s "on the injected clock", and
  nothing in the task reads loop time ([Teardown](plan.md#teardown-and-rollback),
  One clock).
- **The code says:** the manual clock moves only when a test calls `advance`
  ([conftest.py](../../code/management/tests/conftest.py)). `draft_api`
  tears down in `TestClient.__exit__`, after the test body, and the
  `test_draft_recovery.py` fixtures tear down on context exit. No
  `pytest-timeout` is configured.
- **The risk:** an attempt stalled by regressions 2, 3 or 5 never reaches its
  2 s timeout at teardown. The test hangs until the CI job times out, and
  regression 11's "within 64 s of clock time" proves nothing.

**Recommended:** Option A: teardown stays bounded in clock time, and a hang becomes a failure.

| Option | Description |
| --- | --- |
| A | During teardown the manual clock auto-advances: whenever every waiter is blocked on the clock, it jumps to the earliest due time. A real-time watchdog of a few seconds in the fixture harness reports `teardown_unknown`, fails the test and still disposes of the data. The task itself still never reads loop time. |
| B | Only the real-time watchdog, with no auto-advance. A stalled teardown always ends as `teardown_unknown`. |
| C | Each fixture advances the clock itself through each teardown step, and no test may leave a stalled attempt past its body. |
| Short | Your own resolution (10 words or fewer) |

## Q3: Clock plumbing and the builder's callers

**Question:** Which task builds the manual clock and passes it to the partition and the builder? (F3, MEDIUM)

Why it matters: the plan relies on a clock that does not exist yet, and no
task changes the files that need it.

- **The plan says:** advancing the manual clock "moves `Environment.now` and
  wakes the sleeps and timeouts that have come due", and the partition prunes
  expired index entries and counts capacity (One clock, Mechanism, Admission).
- **The code says:** `Environment.advance` only adds to `now`, and `clock()`
  returns a float ([conftest.py](../../code/management/tests/conftest.py)).
  `SyntheticPartition` has no clock and is built before
  `compose_synthetic_drafts` runs (`draft_environments`, `draft_store` and
  [editor_app.py](../../code/management/tests/editor_app.py)).
  `compose_synthetic_drafts` returns a `DraftEventGuard` today and is also
  called by `draft_api`, `reopen()` and the browser host.
- **The gap:** no task lists `tests/conftest.py`, the partition constructors or
  the three builder callers. Nothing says how a waiter on the portal loop is
  woken from the main thread, or how many overdue passes run after a large
  jump (existing tests advance up to 23 h 55 min).

**Recommended:** Option A: one named clock and every changed caller listed in T018.

| Option | Description |
| --- | --- |
| A | T018 adds one `ManualClock` in `tests/conftest.py` with `now`, `sleep` and `timeout`, which wakes waiters on their own loop with `call_soon_threadsafe`. After a jump it runs at most one catch-up pass. The clock is passed to `ContainerDouble` and `SyntheticPartition` (with `time.time` in the browser host) and to `compose_synthetic_drafts`, and T018 lists its callers: `draft_api`, `reopen()` and `tests/editor_app.py`. |
| B | Same as A, but the partition stays without a clock: the repository passes `now` into each pruning and capacity call. |
| Short | Your own resolution (10 words or fewer) |

## Q4: `draft_store` tests that never start recovery

**Question:** How are `draft_store` tests that commit receipts but never enter the recovery context held to the teardown rule? (F4, MEDIUM)

Why it matters: FR-009 and SC-006 require a failing teardown whenever
attribution remains pending, but most `draft_store` tests would never be
checked.

- **The plan says:** the finalizer fails only "a test that started the task
  without completing teardown" ([Where recovery runs](plan.md#fr-009-synthetic-attribution-recovery)).
- **The code says:** the existing `draft_store` scenarios, against both the
  local and double stores, commit receipts and never enter a new context.
  `draft_store` has no audit sink, so a task started there could deliver
  nothing ([test_drafts.py](../../code/management/tests/integration/test_drafts.py)).

**Recommended:** Option A: every test that commits a receipt is checked the same way.

| Option | Description |
| --- | --- |
| A | `draft_store` gets a fixture-owned sink. If the scenario never entered the context, the finalizer still runs teardown (final pass and count) in its own `asyncio.run`, with the same marker rule, and disposes of the data. |
| B | The finalizer fails any `draft_store` test that commits a receipt without entering the context. |
| C | Limit the rule to fixtures that start the task, and state the exemption in FR-009 and SC-006 (a specification change). |
| Short | Your own resolution (10 words or fewer) |

## Q5: Sink outages that end before teardown

**Question:** How should tests take the sink offline so that the state lasts through teardown? (F5, MEDIUM)

Why it matters: the plan's own example of a `teardown_pending` test would tear
down clean, and the marker rule then fails it.

- **The plan says:** the marker covers "the publication test that ends with
  the sink offline" ([Teardown](plan.md#teardown-and-rollback), T019).
- **The code says:** that test and the restart test take the sink offline with
  `monkeypatch` ([test_configuration_publication.py](../../code/management/tests/integration/test_configuration_publication.py),
  [test_drafts.py](../../code/management/tests/integration/test_drafts.py)).
  pytest undoes `monkeypatch` before `draft_api`'s lifespan shutdown, so the
  final pass sees a working sink and delivers.
  The `malformed` and `foreign` faults change the store directly, so they do
  stay pending as intended.

**Recommended:** Option A: the outage a test sets up is the outage teardown sees.

| Option | Description |
| --- | --- |
| A | The fixtures own a sink switch (for example `sink.offline`) that persists through teardown. Tests that need an outage at teardown use it instead of `monkeypatch`, and T019 lists them. |
| B | `draft_api` depends on `monkeypatch`, so its teardown runs before the patches are undone. This is implicit and affects every patch in those tests. |
| C | Drop the example and mark tests from their observed outcomes. |
| Short | Your own resolution (10 words or fewer) |

## Q6: The specification's teardown rule and the marker

**Question:** Should the specification say that a test that expects pending attribution passes, while still alerting and disposing? (F6, MEDIUM)

Why it matters: the plan now contradicts the specification it implements.

- **The specification says:** "fail the test run and alert when attribution
  remains pending or its count is unknown" ([FR-009](spec.md#functional-requirements),
  the Session 2026-12-21 clarification, and SC-006: "teardown fails on pending
  or unknown counts").
- **The plan says:** a test with the `teardown_pending` marker fails unless the
  outcome is `teardown_pending`, so a pending count passes that test
  ([pass 5 Q5 A](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7919040581)).

**Recommended:** Option A: keep your pass 5 decision and make the specification match it.

| Option | Description |
| --- | --- |
| A | Amend FR-009's teardown bullet and SC-006: teardown fails unless the test declares that it expects attribution to remain pending; an unknown count always fails; it alerts and disposes in every case. This changes `spec.md`, so clarify and every later gate reopen before the next analysis pass. |
| B | Keep the specification and drop the marker. Tests that leave receipts undeliverable advance the clock past the deadline before teardown, so the count is zero. Regression 11 checks the failing outcome by calling the teardown step directly. |
| Short | Your own resolution (10 words or fewer) |

## History: answered analysis pass 5

Pass 5 analyzed the FR-009 design-only revision at
[b969d3fe](https://github.com/PerfectThymeTech/allegro/commit/b969d3fe77b546b041db5ad5eb442d521ae676a0)
and posted its questions at [0c866c17](https://github.com/PerfectThymeTech/allegro/commit/0c866c172888a8a09e8feaab2fe1f2fff42bbf94).
[@marvinbuss answered](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7919040581) Q1–Q8 with A. The answers changed only the plan,
its supporting artifacts and tasks T016–T021, not the specification.

### Pass 5 Q1: Owner and actor check in host recovery

**Question:** Should the host's receipt read bind the receipt to its owner and actor, instead of skipping that check? (H1, HIGH)

**Answered A:** the host read binds `stored.owner` to `owner_key` of the host's environment, the host's tenant and `receipt.actor_ref`, and checks the index entry's owner digest. A mismatch emits `conflict` without acknowledging (plan step 3.1, data-model.md, T016, regression 4). The omission left the threat model, and the review question became "the host-side identity binding".

### Pass 5 Q2: Capacity error through the draft handlers

**Question:** How should the capacity error pass the draft repository's own error handlers, so a refused mutation is never treated as an uncertain commit? (H2, HIGH)

**Answered A:** `draft_repository.py` joined T017. Its publish and commit handlers re-raise the capacity error before any recheck or reconciliation, and regression 6 tests save, discard, update and publish refusals end to end.

### Pass 5 Q3: T018 documents recovery before the fixtures run it

**Question:** Which task should rewrite the runbook's recovery introduction and its `pending` and `backlog` row? (D2, MEDIUM)

**Answered A:** the runbook introduction and the `pending` and `backlog` row moved from T018 to T019. T018's new rows say the task emits them once a fixture starts it.

### Pass 5 Q4: Where the fixtures start the task

**Question:** Which fixtures should start and stop the recovery task, and on which event loop? (C3, MEDIUM)

**Answered A:** `draft_api` starts and stops the task through the lifespan of the app it creates, on the TestClient's portal loop. `draft_store` and the recovery fixtures run it in the scenario's own `asyncio.run`, and `draft_environments` gets no task. `compose_synthetic_drafts` returns the task unstarted, because the browser host also calls it.

### Pass 5 Q5: Existing tests that leave receipts pending

**Question:** How should existing tests that leave a receipt pending behave once T019's teardown fails on a pending count? (C4, MEDIUM)

**Answered A:** the modules that reuse `draft_api` joined T019. A test that deliberately leaves a receipt pending or undeliverable carries a `teardown_pending` marker, registered in `pyproject.toml`; all others must tear down clean.

### Pass 5 Q6: One clock for timeouts and deadlines

**Question:** Which clock drives the schedule, the timeouts and the cutoff, and how do the tests control it? (A2, MEDIUM)

**Answered A:** one injected clock with `now`, `sleep` and `timeout`, sharing the repository's clock, drives the schedule, timeouts and cutoff. Regressions 2, 3, 11 and 13 run on it.

### Pass 5 Q7: Delivery bound at the deadline edge

**Question:** Should the six-minute delivery guarantee state the exact window it covers? (A1, MEDIUM)

**Answered A:** the guarantee covers a receipt with no `conflict`, for any window that starts after its commit and ends by `floor(deadline) − t`. Regression 9 tests that edge.

### Pass 5 Q8: Security docs wording after the review

**Question:** How should the shipped documentation describe the global capacity trade-off? (D3, MEDIUM)

**Answered A:** the shipped docs from T017 cite the recorded security review decision. "Pending" stays only in plan.md, research.md and the threat model.

## History: answered analysis pass 4

Pass 4 analyzed the FR-009 design-only revision at
[2c2db53e](https://github.com/PerfectThymeTech/allegro/commit/2c2db53e46d25e026f8e7c1414eff401351b7b14).
[@marvinbuss answered](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7913126359)
Q1–Q4 and Q6–Q9 with A and Q5 with B. An unpublished cloud session then ran
an unrecorded analysis pass and found two more items, F5 and F6, which
[@marvinbuss answered](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7917280370)
with A. That session's work was never pushed, so the answers were reapplied
locally. Q7 changed the specification and was recorded as a clarification,
which reset clarify and every later gate.

### Pass 4 Q1: Documentation in the same push

**Question:** How should the FR-009 documentation and runbook rows ship with the behavior they describe? (D1, CRITICAL)

**Answered A:** fold T021 into the behavior tasks. T017 ships the capacity
refusal in `docs/security.md` and `docs/configuration-guide.md` and an
`overload` runbook row. T018 ships the host recovery boundary, the threat
model summary and diagram, the `overrun`, `at_risk` and `unavailable` rows and
the rewritten `pending` and `backlog` row. T019 ships the teardown contract,
rollback and `docs/testing.md`. T021 becomes a final link and diagram check.

### Pass 4 Q2: What one attempt covers

**Question:** Should condition A and the start rule apply to the whole attempt and to the store's effective cutoff, instead of to each call and the raw deadline? (F1, HIGH)

**Answered A:** condition A covers the whole attempt (receipt read,
publication metadata read, append and acknowledgement) within `t`, and an
attempt starts only when `floor(deadline) − now ≥ t`. Applied in plan.md,
data-model.md, research.md, regression 9 and T018.

### Pass 4 Q3: Metadata-only publish delivery

**Question:** How should host recovery build a publish's audit record without reading the revision's configuration? (F2, HIGH)

**Answered A:** a host-only `SyntheticPartition` read returns only a committed
revision's `id`, `createdAt` and `createdBy` and fails closed for anything
else. Applied in plan step 3.2, data-model.md, T016 and T018, with a test that
host recovery never fetches or validates a configuration graph.

### Pass 4 Q4: Where admission runs

**Question:** Where should the capacity check run so that every test store enforces it and a refused publish stays distinguishable? (C1, HIGH)

**Answered A:** one pre-commit admission check that both `SyntheticPartition`
and `ContainerDouble` call before writing, a typed capacity error that
survives the publish wrapper, and tests of save, discard, update and publish
against both stores with exactly one `overload` per refused mutation.

### Pass 4 Q5: Browser host teardown

**Question:** How should the browser host run its final pass and report its teardown result when the harness stops it by force? (C2, HIGH)

**Answered B:** the browser host never starts the task. Only the in-process
fixtures run recovery and teardown checks. This narrows the decision of
2026-12-21 for that one host; plan.md and `docs/testing.md` state the
narrowing.

### Pass 4 Q6: Tests that prove SC-006

**Question:** How should the tests prove SC-006's per-receipt timing, response isolation and single record across two hosts? (E1, HIGH)

**Answered A:** regression 13 follows every receipt across the whole 3600 s
window with the sink down (at least nine attempts, no gap above 360 s, no
attempt after the cutoff); regression 12 and the threat model compare
response shape and owner data, excluding the `operation` value; regression 10
gives both hosts one partition and one audit sink on one event loop.

### Pass 4 Q7: Retries of committed actions

**Question:** What should "retries of committed actions keep their recorded outcome" mean? (F3, MEDIUM)

**Answered A:** a retry of a committed action is never refused for capacity
and never applied twice. Reconciliation returns the committed result, and a
stale client retry gets today's conflict and reloads the committed state.
Recorded as a clarification in the [specification](spec.md#session-2026-12-21).

### Pass 4 Q8: What editors see on refusal

**Question:** What should an editor see when a draft action is refused at capacity? (E2, MEDIUM)

**Answered A:** T017 maps a draft 503 in `state/drafts.py` and both editor
save paths to one message, for example "Temporarily unavailable. Reload to
check saved changes, then try again.", with state tests for save, update,
publish and discard.

### Pass 4 Q9: Alert and risk wording

**Question:** Should we align the alert definitions and the "accepted risk" wording across the artifacts? (F4, MEDIUM)

**Answered A:** `overload` is one alert per refused mutation; the reason list
keeps `backlog` and `denied`; regression 3 pushes the pass total past `B`
with stalled attempts plus overhead; and research.md, plan.md and T021 call
the global cap a known trade-off pending the security review and approval.

### Unpublished pass F5: Teardown runbook rows (MEDIUM)

**Answered A:** the teardown alert rows (`teardown_clean`, `teardown_pending`
and `teardown_unknown`) ship in T018 with the alert reasons.

### Unpublished pass F6: Regression 8 cutoff (LOW)

**Answered A:** regression 8 uses `floor(deadline)` instead of the raw
deadline.

## History: answered analysis pass 3

### Pass 3 Q1: Synthetic-only drafts and review timing

**Question:** Do you approve the spec, plan and 13 tasks at 8b45fce for the disposable synthetic host only, with explicit Constitution X deferrals for identity/security, data/privacy and management/platform design reviews? All three reviews remain due before first activation or any affected live operation, whichever comes first.

**Answered A:** [@marvinbuss approved the synthetic-only increment and explicitly
deferred the three design reviews](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7897677535)
on 2026-12-21. The [approved revision](https://github.com/PerfectThymeTech/allegro/commit/8b45fce38c02372833e96771268df18ca42f5e78)
covers one owner-only draft per environment across both editors, restore and
discard, accessible change review, conflict-safe update and publication, and
metadata-only audit. No Releases work, shipped opt-in, live binding, real
data, permission or retention change, deployment, activation or merge.

**Recommended:** Option A only for this reversible test-host scope. Keep all shared-writer, disabled parity, upgrade and rollback proof and independent PR reviews mandatory before merge.

- **Before merge:** [T005/T009 and T013](tasks.md) must prove atomicity
  including maintenance races, unchanged shipped behavior and operation counts
  by default and in every environment, and fixture cleanup. Stop if isolation
  or reversibility is uncertain.
- **Deferred reviews:** the Console drafts owner tracks the [three independent
  decisions](plan.md#isolation-and-review-checkpoints) in [#298](https://github.com/PerfectThymeTech/allegro/issues/298).
  Each review, evidence and blocker resolution must cover the exact resulting
  revision before the deadline above, including before affected live planning,
  provisioning, deployment or qualification. No live action is authorized.

| Option | Reply on [PR #290](https://github.com/PerfectThymeTech/allegro/pull/290) |
| --- | --- |
| A | `@copilot approve synthetic-only intent at 8b45fce and explicitly defer the three named design reviews as proposed in pass 3 under Constitution X` |
| B | `@copilot Q1: B` and describe changes or require the reviews before approval. |

## History: answered analysis pass 2

[Maintainer response](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7897505028)
to [pass 2 at 09e76ff5](https://github.com/PerfectThymeTech/allegro/blob/09e76ff5494b539a1e7b5718cc11561cc05d1a8f/specs/129-per-user-drafts/questions.md):
Q1 A links [#298](https://github.com/PerfectThymeTech/allegro/issues/298)
under #129. This supplies the handoff, not review evidence, a deferral or
implementation approval.

## History: answered analysis pass 1

Design revision [d18e263](https://github.com/PerfectThymeTech/allegro/commit/d18e26341fff82c5745ce7d945da758de576de38).
[Maintainer response](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7897217742):
Q1 B narrows the design to an isolated, reversible synthetic increment;
Q2 A requires the same repository check for all writers, including maintenance.
Neither answer grants a review deferral, retention period, access or approval.

### Pass 1 Q1: Independent reviews for the disabled increment

**Question:** Who will provide the independent identity/security, data/privacy and management/platform decisions for this design before intent approval? (A1, HIGH)

Why it matters: [The design](plan.md#constitution-check) requires current authority
and a fixed approved retention limit. Existing session roles cannot establish
immediate revocation, and audit retention is not a draft policy. Synthetic
tests cannot establish either live control. [Constitution X](../../.specify/memory/constitution.md#x-specification-before-code)
requires independent review for sensitive data. No exception was requested.

**Recommended:** Option A: Obtain revision-linked owner decisions on revocation, expiry and backups, audit recovery, transaction safety and cost. Keep live bindings absent and fail closed without reviewed inputs.

| Option | Description |
| --- | --- |
| A | Name the independent owners and link their decisions on this PR. Record evidence in the ledger and resolve findings before approval. Naming owners alone leaves this open. |
| B | Request a narrower design for independent review, identifying the affected boundary. No new permission, retention period or deferral is implied. |

### Pass 1 Q2: Publication outside the editor

**Question:** How should a maintenance publish racing the first save or an update participate in the live-version check? (A2, HIGH)

Why it matters: [The version marker](data-model.md) works only if every
publisher advances it. [Default prompt maintenance](../../code/management/management_app/services/apply_default_prompts.py)
constructs its own repository and calls `publish` outside the web application
(lines 62, 92–94). [T005 and T009](tasks.md) do not explicitly test that
independent path. An editor could otherwise finish an update against stale live
state even though the final publish would be blocked.

**Recommended:** Option A: Make participation a repository invariant for an enabled store. Race maintenance against save and update in synthetic tests; require reload on mismatch and no extra operations in disabled stores.

| Option | Description |
| --- | --- |
| A | Clarify marker initialization and enforcement in the data model and T005/T009. Include `tests/integration/test_apply_default_prompts.py` alongside the publication tests. Do not wire a live policy. |
| B | Require maintenance to be excluded while the capability is active. Specify and test a server-enforced exclusion and safe recovery before considering activation. |

## History: answered clarification round 1 after the #129 rewrite

The [original five questions](https://github.com/PerfectThymeTech/allegro/blob/fa040b679a5c51ffada08c89280f84e79a9a0ed4/specs/129-per-user-drafts/questions.md)
were superseded, not answered.

[Maintainer response](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7896975436):
Q1: A, Q2: A, Q3: A. Recorded in the [specification](spec.md#clarifications).
Clarification only; no implementation, activation, deployment or merge approval.

### Clarify Q1: Draft privacy and overlap warnings

**Question:** Should only the owning editor see draft content, and what should another editor see when their changes overlap? (FR-003, FR-007)

Why it matters: Editors need a warning without gaining access to a colleague's unpublished work.

**Recommended:** Option A - Keep content owner-only and flag the shared targets in each editor's own draft without identifying the other editor. This is enough to locate the overlap.

| Option | Description |
| --- | --- |
| A | Each owner sees which of their own targets overlap, not the other editor's identity or values. |
| B | Each owner sees only that an overlap exists, without specific targets or names. |
| C | Also name the other editor on the shared targets, subject to explicit identity-disclosure review. |

All choices keep the warning advisory and within the environment. No peer draft,
diff or audit access, new role or change to existing audit permissions is granted.

### Clarify Q2: Lifetime and role removal

**Question:** Within approved retention limits, how long should a saved draft remain recoverable if the editor stops working on it or loses the role? (FR-002)

Why it matters: Losing access should not silently destroy work or allow sensitive data to be kept indefinitely.

**Recommended:** Option A - Revoke access immediately on role loss. Keep the draft until publish, discard or the approved retention limit, whichever comes first, without deleting it just because the role changed.

| Option | Description |
| --- | --- |
| A | No additional inactivity expiry. The same owner can resume if access is restored while the draft is retained. |
| B | Apply a shorter inactivity limit as well. Specify the duration in your reply. |

Both choices immediately deny former editors access. Neither extends existing
retention or changes audit retention. An unconfirmed policy is not permission
to store drafts indefinitely.

### Clarify Q3: From draft status to review

**Question:** Should the top bar show the provisional revision and count beside Review and publish, leading to one small dialog for review and any required update? (FR-006–008)

Why it matters: Editors should see how much work is pending and whether they can publish, even on a narrow screen or with a keyboard.

**Recommended:** Option A - Follow the issue's layout: a status pill followed by Review and publish in the existing shell slots, both opening the same interim dialog. Show any update requirement before the publish action.

| Option | Description |
| --- | --- |
| A | Show “Draft R14 · 4 changes” then “Review and publish”; either opens review with the count, warnings, update path and publish action. |
| B | Keep the same order but make the pill a non-interactive status. Only “Review and publish” opens the dialog, giving one keyboard stop. |

In both flows hide empty controls, shorten the pill on narrow screens while
keeping the count and action accessible, and show a sidebar badge only when
Releases exists. The examples do not prescribe copy or pixel measurements.
