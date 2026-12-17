# Management profile data model

The version is in the [contract](contracts/profile.md) filename. The increment
reads local inputs only. Workflow identities describe supplied observations,
not enabled producers. No new persistence or migration is required. Timings are
finite nonnegative seconds from monotonic clocks. Counts and totals are
derived from the same records for JSON and Markdown. Never sum overlapping
layers. Wall-clock job data stays in the offline benchmark input.

| Entity | Fields and invariants |
| --- | --- |
| Run | `run_id`, `attempt`, `platform`, `kind`, `outcome`, `suite_seconds`, `phases`, `modules`. CI run and attempt IDs or a generated local ID; platform `windows` or `ubuntu` for benchmark runs. Product export occurs once at run level. |
| Module | `module`, `seconds`, `tests`, `phases`. Unique repository-relative management test module. Include collected modules even if never reached. Sum disjoint test execution intervals in that module; sort descending, then by module. |
| Test | `id`, `seconds`, `outcome`, `phases`. One entry per collected ID, with setup, call and teardown slots. Measure the outer test protocol once. Sort ties by ID for the slowest ten. |
| Phase | `name`, `seconds`, `outcome`. Names: `setup`, `call`, `teardown`, `export`, `compile`, `readiness`, `browser_startup`, `cleanup`. Preserve multiple host spans in order; attribute a shared fixture once to the triggering module. |
| Manifest | Derive ID to outcome and phase outcomes from tests, retaining multiplicities until duplicate checks finish. Counts, ID sets and outcomes must agree. Timings are not part of equality. |
| Benchmark observation | Repository, workflow, event, job, run/attempt, actual checkout SHA, workload, tier, image, platform, variant, kind, suite time, job timestamps, run creation, event-specific completion, billed minutes by runner class, pricing basis, parity and failure evidence. Keep these extra fields outside the v1 profile in the [observation contract](contracts/profile.md). |
| Decision | Cohort sample sizes, exclusions, medians, p95s, queues, billed minutes, relative cost, flake and parity results. Decisions: incomplete, retain unsplit, eligible for separate consideration, or (only with pilot evidence) keep/revert. |
| Future partition plan | Module to one Windows partition, measured seconds and expected totals. No execution or workflow configuration in this PR. |

## Identity and lifecycle

Use normalized relative module paths and safe test identifiers. Keep raw
node IDs in memory only. For parameterized cases use a deterministic opaque
identifier over the normalized full ID, not argument values in labels. Require
stable IDs across platforms; reject collisions and unstable or unsafe module
names. A difference must be visible by safe ID, never by printing the raw input.

Run starts `incomplete`. Register the complete collection before execution;
untouched slots are `not_run` with null seconds, never fabricated zeroes.
A started phase remains `incomplete` until its terminal report. Terminal
phase outcomes are `passed`, `failed`, `error`, `timeout` or `skipped`.
Keep setup and teardown errors independently of call failures. A suppressed
call after failed setup stays `not_run`. Treat unexpected skips, xfail/xpass,
duplicates and collection errors as invalid for parity, never as success.
Normal completion records `passed` or `failed`; interruption retains
`incomplete` and all completed measurements. No incomplete run enters a green
cohort. Discard stale files on a new invocation, not after a failure.

`Run.kind` encodes the exact restore pattern. Use verified results only:

| Dependency | Frontend | `Run.kind` |
| --- | --- | --- |
| Miss | Miss | `cold` |
| Hit | Hit | `warm` |
| Hit | Miss | `mixed-dependency-only` |
| Miss | Hit | `mixed-frontend-only` |
| Missing or unverified | Any | `unknown` |
| Any | Missing or unverified | `unknown` |

Keep raw cache evidence outside timing payloads. Do not infer a miss from a
missing signal or infer warmth from elapsed time or OS. `unknown` does not
change the test or report outcome. Preserve every manifest for parity before
selecting timing samples. Report actual counts for each kind, including zero
naturally cold runs. Do not commit raw runs, identifiers, exceptions, manifests
or job logs.

## Comparison identities

Bind each v1 file to exactly one observation. Different workflows have
independent run IDs and attempts; neither identifies the tested revision.
Parity uses the same repository, actual tested SHA, variant, workload and
full tier, comparing the complete Windows and Ubuntu manifests, not timings.
Report ambiguous or absent matches explicitly. Compare inventories and
outcomes across baseline and optimized versions as a separate invariant.

Timing samples are distinct first-attempt green runs within one repository,
workflow, event, job, platform, image, workload, tier, variant and verified
restore pattern. Contrast variants only with the other dimensions fixed.
Nightly completion and PR `Project checks` completion are different clocks,
not interchangeable fields. A missing required timestamp is not zero.
