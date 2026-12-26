# Foundation delivery contract v1

Reader and proposed integration contracts. See the [metric definitions](../data-model.md)
and [integration register](../plan.md#integration-register). The revised
#236 supports **offline verification only**. Supply sanitized responses
and disposable sinks explicitly in tests. No credentials, network fallback,
environment switch or real producer hook. Direct use without an offline
source must fail before I/O with a fixed diagnostic and nonzero exit.
The live reader below belongs to W2; producer wiring belongs to W1. Workflow
triggers, summaries, writes, gate enforcement and live selection below are
obligations of later integrations, not capabilities activated by this PR.

Compatibility: This is version 1 with no existing consumers, and it changes no current command, check or format. Readers reject unknown versions and fields. Inventories registered for earlier workflow files keep their meaning.

## Maintainer reader

`python3 code/tools/scripts/ci_delivery.py --from <UTC> --until <UTC> [--run <id>] [--format markdown|json] [--windows]`

Default to Foundation only. `--windows` reads only `windows-validation.yml`,
separating `schedule` from `workflow_dispatch`. Neither has a candidate
inventory, `Project checks` endpoint, last-required signal or draft comparison.

Use inclusive/exclusive ISO timestamps, at most seven days per request,
and a positive run ID for drill-down. Default Markdown goes to stdout.
The weekly schedule uses the previous complete UTC week, writes the same
tables to the job summary, and starts no Foundation runs. Page large
detail tables into bounded sections with explicit omitted counts and
on-demand run IDs. Never silently truncate the population.

1. PR, queue and main tables: queue vs execution, last required signal,
   Project latency, median/p95, denominators, outcomes, retries, minutes
   and cancelled share. Show provisional or incomplete data prominently.
2. Per-job phases, counts and cache state; link to the known run by numeric
   ID. Producers must summarize available local durations, outcome and counts;
   provider completion and later independent results come from the reader.
3. Draft comparisons by run and aggregate: coverage, observed vs projected
   minutes and first failure, misses and indeterminate cases. JSON carries
   the same typed rows, schema version and cutoff.

Use only this repository's GitHub REST API via an existing read-only
credential. List `ci.yml` runs by creation, split saturated time windows
at the 1,000-result boundary, paginate at 100, deduplicate IDs, get jobs
for each attempt, and retrieve only necessary check metadata and
annotations. Cache lookups within a report. Fixed host and paths, bounded
pages and response sizes, finite request deadlines, respect rate-limit
remaining and reset. Do not follow arbitrary links or print API bodies.
Exit 0 for valid reports including small samples, 2 for bad arguments,
1 with a sanitized diagnostic and explicit partial coverage on inaccessible
history, truncation or rate exhaustion. No validation job depends on it.

## Candidate inventory

For `ci.yml` drafts, ready heads, merge groups, main and validated Foundation
dispatches, the core is `native` (Ubuntu), `images`, `terraform` and `e2e`
(journey). The two changes are independent.

At [#253's landed revision](https://github.com/PerfectThymeTech/allegro/commit/4d5b5a92cf85edfdf6e4145d512d213da5376c64):

| Workflow (Actions ID) | File blob | Event and job identity |
| --- | --- | --- |
| [Foundation CI](https://github.com/PerfectThymeTech/allegro/blob/4d5b5a92cf85edfdf6e4145d512d213da5376c64/.github/workflows/ci.yml) (`398048547`) | `4b9283f992c5c9a22341caa178baa29e2d121999` | `pull_request`, `merge_group`, `push` to main: core only, `native` on `ubuntu-24.04`. `workflow_dispatch` stays diagnostic. |
| [Windows validation](https://github.com/PerfectThymeTech/allegro/blob/4d5b5a92cf85edfdf6e4145d512d213da5376c64/.github/workflows/windows-validation.yml) (`457635107`) | `ef7c7901767b19fbc8a00a702b245f3cffd2d2b7` | `windows` on `windows-2022`, `schedule` and `workflow_dispatch` separately. No candidate slots. |

At [#235's landed revision](https://github.com/PerfectThymeTech/allegro/blob/255fbb9ca2e00b1084ec8dda851a1bf254fd0fd2/.github/workflows/ci.yml),
Foundation `398048547` uses blob `bed6734a18a7bef2281171e86785a7e43624e5dc`.
All four events now require core plus `candidate-history` (display name
`Candidate package history`); dispatch alone also runs the independent
repository report. Windows is unchanged. Preserve `ready_for_review`.

At [#284's landed revision](https://github.com/PerfectThymeTech/allegro/blob/9a801999da5c652772969e59425e5663a849d1bf/.github/workflows/ci.yml),
Foundation `398048547` uses blob `5fdb8b29beb50e1af665cf7040ab758f40906b0b`.
It retains #235's events, `ready_for_review` and five required results.
Keep its timings separate: the journey no longer sets up Node or runs
`ci.py prepare`. Preserve those steps in earlier observations.

Verify repository, path, workflow ID and event before mapping a blob.
Rows one, three and four below have landed; row two is synthetic only.
This models membership, not proof that live receipt checks already exist.

| #253 in revision | #235 in revision | Mandatory results and distinct receipts |
| --- | --- | --- |
| No | No | Core + native Windows |
| No | Yes | Core + native Windows + `candidate-history` |
| Yes | No | Core only |
| Yes | Yes | Core + `candidate-history` |

**Live gate.** Encode the reviewed membership in the workflow's named
dependencies and reducer, independent of the reporting lookup. For each
expected job/OS require a successful result and one unique full receipt
from its terminal mandatory step. Match workflow, event/action and draft
state where applicable, run ID, attempt, job/OS and actual checkout SHA
against the current candidate. Reject missing, duplicate, partial,
malformed, stale or mismatched proof. Never fill a slot from another run,
including Windows validation on the same SHA, a prior draft or a rerun's
carried outputs. No historical receipt backfill.

**Reporting.** Resolve the workflow file blob at the verified tested
revision. Register each reviewed landed blob with its workflow and events;
preserve earlier entries. Never use a proposal SHA, today's default branch,
job count, observed success or selection as a fallback. An unknown mapping
leaves clocks and outcomes visible but inventory and coverage unknown.

Use #235's candidate checkout: PR test merge (also for validated dispatch),
or the event commit on main and merge groups. Require its terminal success
and matching receipt; neither telemetry nor the separate dispatch-only
all-ref `repository-history` report can substitute. The latter is outside `Project checks`.

Report history queue, execution, phases and outcome once per execution,
without origin strings or scan output. Show missing required history as
incomplete coverage, not a smaller inventory. Do not count it as a fifth
top-level signal or demand it retroactively from pre-integration runs.

## PR cancellation

The request notification starts a check, not a cancellation. Use only
GitHub metadata from fixed endpoints in this repository. Bound pagination
and request time; incomplete or inconsistent evidence means no write.

1. Resolve `ci.yml` to its workflow ID. Fetch the triggering run and
   potential targets by distinct positive run IDs. Verify repository,
   workflow ID and path, `pull_request` event, first attempts and a
   unique association to the same open PR and source repository. Require
   a current-head triggering run and a queued or running target. Never
   target the trigger, another PR, push, merge group, dispatch or rerun.
2. Prove strict order. For a changed head, verify the target head is
   an earlier revision of this PR and a strict ancestor of the current
   head using GitHub's PR commits and comparison. For an unchanged head,
   require a currently ready PR and a complete PR timeline: the target
   must predate the latest `ready_for_review` transition and the new run
   must follow it. Account for intervening conversions back to draft.
   Protect **all** runs at or after that boundary. Never infer order
   from IDs, delivery or start order, current draft flag or SHA alone.
   Ties, ambiguous associations, unverified head changes or missing
   transitions leave the runs alone.
3. Immediately before each request, re-fetch both runs, PR and ordering
   evidence. Repeat the checks and require unchanged identities, attempts,
   head and transition, with the target still active. On any change,
   error or lost proof, stop without cancelling. Otherwise request only
   `POST /repos/{owner}/{repo}/actions/runs/{older_id}/cancel`. No forced
   cancellation, blind retries or alternative target on failure. Duplicate
   notifications must repeat the checks, never reuse a prior decision.

Log only validated run IDs and fixed decision reasons. Never use run
titles, annotations, receipts or reporting data as cancellation authority.
An accepted request is not proof of cancellation; report actual outcomes.

## Incremental collection

Only the reporting workflow collects hourly slices and reduces the
previous UTC week. Use the same reader as the CLI. Bound each pass by
a request cap, remaining repository quota less a reserve, response size
and elapsed time. Include discovery, retries, pagination and artifact
reads in the budget. Stop before exhaustion, save progress and resume
on later schedules without starting tests or increasing permissions.

- Record covered half-open UTC creation intervals, cutoff, unfinished
  IDs, gaps and continuation position alongside versioned, validated
  observations. Keep sanitized reporting artifacts for 14 days, never
  raw responses or credentials. Accept only artifacts from this repository's
  scheduled reporting workflow on the default branch. The artifact and
  independently supplied source metadata must be JSON objects, including the
  artifact's `workflow_run` and the source's `repository`. Reject absent or
  non-object metadata before opening the archive. Bound compressed and
  decoded sizes and validate the schema again on read.
- Reconcile overlaps by [provider IDs](../data-model.md#identity-and-lifecycle).
  Keep the newest valid observation at or before cutoff per execution.
  Refresh unfinished jobs, independent signals and the window's run list
  to find late retries even for runs created in earlier slices. Fetch
  changed attempts and recompute totals without counting carried jobs twice.
- Prioritize missing, expired or rejected intervals and unresolved IDs on
  the next pass. Never infer coverage from artifact presence. If gaps
  remain at reduction, list them and mark totals incomplete. Backfill
  from retained history when available. Retries after cutoff affect a
  later report, not a frozen comparison.
- After recovery, require identical rows, exclusions, counts and metrics
  for weekly and on-demand reports from the same history and cutoff.
  Test with a simulated quota before the disabled tools merge. The
  [two #232 pre-activation proofs](../quickstart.md#before-first-activation)
  require real history and a maintainer's timed diagnosis, not fixtures.
  Verify actual weekly operation separately after integration under #232.

## Optional producer data

Optional for validation, required when the producer runs: a sanitized
summary and `delivery-v1` notice. Emit one compact, single-line,
size-bounded JSON object per job, with positive `run`, `attempt`,
allowlisted `job`, `os`, `event`,
`action`, `draft` boolean where known, `head`, `base`, `tested` full hex
SHAs where applicable, `cache`, `phases` and optional `shadow`. Bind to
the provider job via its check-run ID. Each phase supplies a fixed ID,
ordinal, nonnegative integer elapsed milliseconds, enumerated outcome and
optional integer test counts by disjoint bucket. Use the existing step
clock for timing if no subphase is available. Cache: hit or miss (no
successful restore) for setup-uv, partial only on explicit evidence,
unknown on missing output and not-applicable if disabled.

Reject multiple matching notices, unknown versions or fields, duplicate
keys, invalid types, unbounded arrays, control characters, mismatched IDs
and non-finite numbers. Treat every annotation as untrusted, even from a
successful job. Emit only validated identifiers and fixed labels. Never
persist paths, test names, fixture payloads, commands, environment values,
URLs from input, logs or raw test reports. Reject invalid detail without
losing provider facts or changing command status. If a runner never
starts or cleanup is interrupted, reconstruct available history and flag
the absent summary and fields. Preserve even runs with zero jobs. Missing
emission after a producer ran is a reporting defect, not a validation failure.

**#238/#242 handoff.** [#238 T024](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7799807769)
recognizes the Windows identity above, not artifact wiring. Keep unknown
restore signals unknown. #238 owns #223 profile production, parity, retention
and benchmark decisions. Confirm artifact name, schema, cache signals and
scope with that owner before separate wiring. Join optional validated totals
only by repository, workflow, event, job, run, attempt, platform and actual
checkout SHA. Keep verified profile cache kind separate from setup-uv status.
Full Ubuntu PR (`ci.yml` / `native`) ends at `Project checks` for profiling;
full nightly Windows (`windows-validation.yml` / `windows`) ends at Windows
completion. Manual Windows and historical Windows PRs replace neither.
Neither endpoint replaces #226's last applicable result. Missing, incompatible,
duplicate or mismatched profiles leave ordinary management timing intact.
Never execute attachments, import test details, add nested time or start
another invocation. Optional here does not relax #238's own parity rules.

## Draft prediction

Use an event-pinned, complete base-to-head PR diff (merge base to head),
including deletions and both rename paths. Validate the PR snapshot before
and after pagination; changed head/base, truncation, missing rename side,
empty, unsafe or inaccessible input → full. Evaluate all paths; any
fallback beats a positive match. Persist reason **codes**, not filenames.

| Single area, after exclusions | Proposed application coverage |
| --- | --- |
| `code/backend/src/`, backend tests | quick including contracts, journey, images |
| `code/management/management_app/`, assets, management tests including browser fixtures | quick including contracts, browser, journey, images |
| `code/e2e/tests/` | journey |
| `code/infra/terraform/`, `code/infra/environments/`, identity tests | Terraform including identity checks |
| Application Dockerfiles alone | images including build, smoke and scans |
| `docs/` Markdown alone | documentation links and Mermaid |

Everything else defaults to full. In particular, unknown, shared (including
`code/contracts/`, common fixtures or tools), mixed areas, manifests,
locks, dependency sources, workflow, configuration and control-plane
inputs always force full. Within eligible roots restrict matches to
recognized source, test and asset types. Quick means the `ci.py quick`
unit/contract set, **not** a second invocation. Browser means the complete
owned-host browser tier. Retain fixed setup, source, harness, dependency,
scan and gating work in every estimate. This includes applicable candidate
history even for docs-only drafts: retain its cost and any first failure.
Use the same revision's inventory on both sides. Retain historical native
Windows observations where required; never count separate Windows runs
as candidate coverage, savings, missed failures or time to first failure.

If the draft producer executes, require its selection even on full fallback.
If it never executes, report selection unavailable, not a full prediction.
Compare actual full observations to the proposed bucket set. Count each
test once (contract within quick); keep unmatched integration failures
visible. Report each failing omitted bucket and its failure count, even
if a selected bucket also failed. Project minutes by subtracting only
measured, disjoint omitted spans from actual execution. For first failure
retain observed queue/start times and subtract only earlier omitted serial
work in that job. No surviving failure → “would miss” if full failed.
Missing outcomes, mixed indivisible spans or cancellation → mark affected
estimates indeterminate and omit them from comparison denominators.
Never claim savings or parity from incomplete
evidence. No branch, command or required result consumes the prediction.
