# Foundation CI delivery research

Decisions for [#226](https://github.com/PerfectThymeTech/allegro/issues/226),
based on the [clarified scope](spec.md#clarifications). These are design
inputs, not a measured baseline or authorization to change CI.

## Why no live adapters in the disabled increment

At [31070456](https://github.com/PerfectThymeTech/allegro/commit/31070456fa9833f93375a3796de5422b342c6bff),
`Reader` falls back to authenticated or anonymous GitHub requests, and
`CI_DELIVERY_DIR` can change a pytest environment and create files on a
normal invocation. Unchanged workflows alone do not rule out local writes
or quota use. Reject flag-only isolation. T031 removed both connections.
The [disabled boundary](plan.md#disabled-increment-proposal-x-and-xi)
still requires proof of inactivity and real isolated overhead before merge.

**Q11 decision.** Retained excerpts can check clock arithmetic but cannot
establish independent agreement for an entire UTC window or how long a
maintainer takes to interpret a report. The revised offline scope keeps
these two obligations [open under #232](https://github.com/PerfectThymeTech/allegro/issues/232#issuecomment-7847005214)
before activation rather than claiming either from synthetic inputs or
requiring real-run qualification to merge disabled tools. Neither the
change of deadline nor routine publication authorizes collection.

## Measure the wait separately

**Decision.** Use [Actions run history](https://docs.github.com/en/rest/actions/workflow-runs)
and [jobs by attempt](https://docs.github.com/en/rest/actions/workflow-jobs)
for the outer clocks and existing step boundaries. Add only missing facts
at the source. [The cited Ubuntu job](https://github.com/PerfectThymeTech/allegro/actions/runs/49665112582/job/152974710742)
was created at 22:38:40 UTC, started at 23:01:07 and ended at 23:18:23 on
December 15: **22:27 waiting vs 17:16 running**, with the dependency audit
failing after the tests passed.

**Rationale.** A job cannot time its own queue or final cleanup. History
survives early failure and cancellation. The issue's 38 successful runs
measure time to `Project checks`, not time to the last required signal or
30 comparable observations in each class. Cancellation cost is observed
work, not guaranteed savings.

**Rejected.** Workflow `updated_at` includes unrelated activity. Summing
parallel jobs estimates demand, not elapsed latency. Log scraping exposes
unbounded text and cannot reconstruct missing attempts. Do not increase
capacity, timeouts or dispatch runs to fill gaps.

## Preserve job and candidate identity

**Decision.** Distinguish the PR head from the checkout of the
[synthetic merge commit](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request).
Verify distinct checkout receipts from every applicable leg.
At [main e0cac8a](https://github.com/PerfectThymeTech/allegro/blob/e0cac8a/.github/workflows/ci.yml)
the Foundation blob `423992ae6682b2de818150d275a6af6ccdc5c008` requires both
native platforms. Preserve that history, including [run 49941565635](https://github.com/PerfectThymeTech/allegro/actions/runs/49941565635):
the Windows timeout remains a candidate failure.
[#253](https://github.com/PerfectThymeTech/allegro/pull/253) landed at
[`4d5b5a9`](https://github.com/PerfectThymeTech/allegro/commit/4d5b5a92cf85edfdf6e4145d512d213da5376c64).
The two [workflow identities](contracts/delivery.md#candidate-inventory)
come from the Git tree at that commit and the repository's Actions workflow
registry, not the PR head. [#235](https://github.com/PerfectThymeTech/allegro/pull/235)
landed at `255fbb9c`; its [Foundation definition](contracts/delivery.md#candidate-inventory)
requires `candidate-history` and already includes `ready_for_review`.
The original and combined inventories each have five legs but differ
in membership. Counts, cutover dates and draft branch hashes cannot establish
coverage; another origin scan would duplicate work.
Keep the separate manual all-ref report outside the candidate verdict. Require a new
run for every ready event, superseding a same-head draft. A shared PR
key alone cannot protect newer work from delayed events: GitHub does
not guarantee concurrency ordering.
Remove shared groups: merely turning off `cancel-in-progress`
can still [replace pending runs](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency).

**Decision.** Use a separate default-branch
[`workflow_run` controller](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_run).
`requested` does not fire on reruns and does not prove which PR transition
caused the run. Check [run identities](https://docs.github.com/en/rest/actions/workflow-runs#get-a-workflow-run)
and [PR timeline events](https://docs.github.com/en/rest/issues/timeline#list-timeline-events-for-an-issue)
before acting. Missing proof costs some overlap, not a lost validation.
Reject granting [cancellation authority](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#permissions)
to Foundation or the reader: neither needs it to test or report.

**Rationale.** At [e0cac8a](https://github.com/PerfectThymeTech/allegro/blob/e0cac8a36f00a01fbf0da266f1bfdfe28bf09062/.github/workflows/ci.yml)
the two native matrix legs supplied one dependency result. The loop
rejected non-successes but an empty list ran zero iterations and passed.
#253 separated Windows. [Since #235](https://github.com/PerfectThymeTech/allegro/blob/255fbb9ca2e00b1084ec8dda851a1bf254fd0fd2/.github/workflows/ci.yml#L357-L380),
`Project checks` requires exactly five results from Ubuntu native, images,
Terraform, journey and candidate history, and every result must be
`success`. An empty list now fails. Keep that guard. The count and outcomes
do not bind each job to its actual checkout and attempt.
[Reruns](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs)
can carry forward outputs, so W3 still needs distinct candidate receipts.

**Rejected.** Looking for a green name anywhere on a SHA confuses draft
and ready runs. Replacing an independent check with telemetry changes
merge authority. [Setup](../../docs/setup.md) and [SDD gates](../../.github/workflows/sdd-gates.yml)
show different event sets: SDD runs for PRs and groups, not main pushes.
Its completion can change after Foundation CI finishes.

## Keep reporting independent of validation

**Delivery decision.** [Pass 5 Q2](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7799807813)
puts inactive tooling first. A workflow on `main` cannot rely on scripts
only present in this PR. Conversely, conditioning this PR on those workflows'
live receipts would recreate the cycle. Keep live obligations with the
[consuming PRs](plan.md#integration-register), not as waived checks or
simulated passes. [#232](https://github.com/PerfectThymeTech/allegro/issues/232)
coordinates rollout; it is not itself authorization for any integration.

**Decision.** Use local numeric counters, a short job summary and a
bounded, versioned job notice for details not in Actions steps. Test
[check-run annotation](https://docs.github.com/en/rest/checks/runs#list-check-run-annotations)
round-trip on organic runs before relying on this transport. Consume only
the known schema; no check writes or job log downloads. The pinned
[setup-uv restore implementation](https://github.com/astral-sh/setup-uv/blob/36300bab3f61b84e19f32b6bd26b7897f3c7e951/src/cache/restore-cache.ts)
uses one key and returns false on no restore **or** error. Do not label a
cold run from a missing output or manufacture partial hits.

**Rationale.** [Static tests](../../code/tools/tests/test_static_checks.py)
protect the native commands, prohibit diagnostic uploads and require
read-only defaults. Notices avoid archive downloads and additional work
on the critical path. They are untrusted, can be missing or duplicated,
and never prove a gate. The weekly reader runs trusted default-branch
code, not code or executables obtained from reported runs.

**Decision.** Spread read-only collection across bounded windows. At the
issue's volume, one jobs and two annotation calls per run would already
require 1,248 calls for 416 runs, above the [standard hourly allowance](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)
of 1,000 per repository. Use validated short-lived reporting artifacts
and a weekly reduction instead of relying on a larger token budget.

**Rejected.** A single weekly crawl risks systematic gaps. A required collector risks failing otherwise healthy jobs.
A privileged completion workflow per revision adds demand and trust
boundaries; a schedule in Foundation CI would start validation itself.
Summary Markdown alone is not a structured history interface.

## Coordinate one management run

**Decision.** Follow [#238's profile contract](https://github.com/PerfectThymeTech/allegro/blob/00dd42c9ca2e0ccd70e1d979850248e5597fa1ab/specs/223-browser-test-profiling/contracts/profile.md)
and [#242 coordination](https://github.com/PerfectThymeTech/allegro/pull/242#issuecomment-7778750375)
for **one** #223 producer. Reuse each platform's existing management
invocation in its own workflow. Agree the
[join contract](contracts/delivery.md) before wiring. #223 owns profiling,
isolation, optimization, ranked details and its benchmark; its necessary
attachment wiring belongs in a coordinated dedicated change to existing
CI, not a second workflow or a second producer in #226.

[#238's new approval](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7799807769)
at `00dd42c9` covers only its T024: recognize the landed Windows producer,
test event/job/OS combinations offline, retain v1 compatibility and leave
unknown restore signals unknown. It does not approve attachment wiring,
new invocations, optimization or a benchmark. #236 consumes no profile files.

**Rationale.** The [testing guide](../../docs/testing.md) requires isolated
origins and forbids overlapping heavy host work. Compare organic runs;
#223's ten per platform/variant and naturally cold samples do not replace
#226's 30-run threshold. Serialize shared edits with the CI integration
owner per [#232](https://github.com/PerfectThymeTech/allegro/issues/232).

**Rejected.** No separate browser run, lane pilot, duplicated setup,
paid capacity or benchmark dispatch. Timing works without profiling.
Coordinate the shadow buckets with #230 now. A default-branch schedule
and future checkpoint rollout cannot be demonstrated by draft fixtures.
#232 verifies live scheduling, real cohorts and comparisons before
[#241](https://github.com/PerfectThymeTech/allegro/issues/241) considers enforcement.
