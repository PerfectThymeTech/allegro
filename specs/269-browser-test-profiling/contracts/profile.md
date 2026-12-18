# Management profile v1

## Producer and files

`uv run --project code/tools --locked python code/tools/scripts/ci.py profile`
is the sole explicit local recording entry point in the proposed increment.
It invokes the existing frontend and test operations once in sequence.
Ordinary `frontend`, `test`, quick and direct pytest invocations never opt in,
including on upgrades with stale files or inherited environment values.
Recognizing a valid T024 workflow, event, OS and job is not permission to
record. No CI switch or workflow step is introduced. A stale checkpoint
cannot authorize a new recording or be mistaken for its result.

Use `code/management/test-results/management-profile-v1.json` and its `.md`
sibling. Use the [data model](../data-model.md) as a closed schema. Reject
unknown fields, duplicate keys or IDs, invalid enum values, non-finite or
negative durations, unsafe paths and mismatched invocation keys. Validate
inputs before rendering. Do not copy raw pytest output, parameter labels,
environment, URLs, ports, paths to hosts, certificates, tokens, caller content,
fixture data or error messages into any artifact, summary or benchmark.

Header: platform, exact `Run.kind` from the [restore table](../data-model.md#identity-and-lifecycle),
management suite elapsed and outcome counts,
clearly marking incomplete data. Show product export separately. Follow with
modules ranked by elapsed time, total and setup/call/teardown, compile,
readiness, browser startup and cleanup columns, then the slowest ten tests
(all if fewer). Distinguish missing from zero. The JSON retains every test
and phase, not just the displayed top ten. Keep both files local. Do not
append to `GITHUB_STEP_SUMMARY` or upload artifacts in this increment.

Write atomically within the target directory. Checkpoint the collection and
completed work before the next expensive operation; flush on handled exits
and preserve the last valid incomplete snapshot on hard termination. No
guarantee of upload after runner loss. Preserve original exceptions and exit
codes, including cleanup and timeout errors. Signal reporting failures
separately using fixed categories; never turn a test failure into success or
replace the primary error. A successful test process with missing or invalid
required evidence must fail validation independently.

## Coordination with #236 (deferred to #223)

This is an interface reservation only. Neither the offline tools nor their
acceptance require this integration. [#263](https://github.com/PerfectThymeTech/allegro/issues/263)
does not own profile upload. No data collection or activation is authorized.

Proposed artifact `management-profile-v1-<platform>-<run_id>-<attempt>`,
default retention. Agree name, version, cache signals and scope with #236
before the dedicated wiring PR. That PR attaches only validated files even
on test failure where available. Bind each to its own source job and actual
checkout SHA from trusted run metadata. A PR head SHA alone is insufficient:
the runner may test a merge commit. Preserve existing required jobs without
requiring a Windows result on a PR. The optional delivery metrics reader may ignore an
absent, duplicate or unsupported profile while retaining ordinary management
timing; **it is not the parity gate**. Never execute artifact contents.

## Offline tools

Invoke `uv run --project code/tools --locked python code/tools/scripts/management_profile.py`
with either command below. Read local files only; no API credentials, dispatch
or rerun behavior. Invalid input or parity failure exits nonzero with safe
categories and differing safe IDs. A complete valid comparison exits zero;
insufficient evidence prints sample counts and exits nonzero as incomplete.

- `compare OBSERVATIONS_JSON`: consume exactly two bound observations with
  opposite platforms, one full manifest each. Verify each file against **its
  own** run, attempt and platform. For cross-workflow parity require identical
  repository, actual tested SHA, variant, full tier and workload. Refuse
  mismatched or unverifiable identity even when the test IDs happen to agree.
  Never require a common run number or infer identity from dates. Reject duplicates before set
  comparison, empty sets, skips, missing phases, incomplete or failed profiles
  and differences in IDs, counts or outcomes. Use the same comparisons within
  and across benchmark variants, allowing distinct run IDs there.
- `benchmark OBSERVATIONS_JSON`: consume a local array of benchmark observations
  from the data model with corresponding profiles supplied by the operator.
  Validate each observation as above. Report historical baseline and
  instrumented pre/post cohorts separately if evidence differs. Include
  historical totals as context only where exact parity cannot be verified.
  For later parent qualification, obtain unsplit baselines organically before
  optimization. No selection by timing or rerunning a failing revision to qualify it.

Each observation supplies `repository`, `workflow`, `event`, `job`, `run_id`,
`attempt`, `revision` (full actual checkout SHA), `workload`,
`tier`, `image`, `platform`, `variant` (`baseline`, `optimized`, or separately
authorized `pilot`), `kind`, `outcome`, `suite_seconds`, `created_at`,
`completed_at`, `checks_completed_at`, `jobs`, `profile` and `new_flake`.
Use UTC timestamps, with `checks_completed_at` null for Windows validation.
`workload` identifies the reviewed suite, invocation, dependencies and runner
configuration apart from the candidate setup change. Never derive it from
success or test count alone. Reject inconsistent provenance, profile values
or duplicate `(repository, workflow, run_id, attempt, job, platform)` records.
Each job has a unique `job_id`, runner class, creation, start and completion
timestamps, billed minutes and unit rate. Reject inconsistent duplicates
between platform rows. `profile` is a filename under the observation directory,
not a URL or arbitrary path; verify containment and reject symlinks. A missing
profile or unknown flake assessment cannot support a keep decision. Historical
context without these fields is reported separately from qualifying rows.

Compare manifests for every run before any timing selection. A missing
manifest remains a parity failure. Check all runs against the corresponding
full inventory, including across variants. For each nightly require an
unambiguous Ubuntu parity witness at the tested SHA; an organic Ubuntu main
run at that SHA may serve even when a PR tested a different merge commit.
Report unmatched revisions and ambiguous matches; never turn them into a
parity pass. Keep Ubuntu-only results visible without implying Windows coverage.
Cross-platform parity is an offline evidence check, not a PR dependency.
An `unknown` kind alone is neither a parity
failure nor an incomplete test run; include its count but never use it in
timing decisions. Require the observation kind to match its profile.

| Source | Eligible timing cohort | Queue-inclusive endpoint |
| --- | --- | --- |
| `ci.yml`, `native`, Ubuntu, `pull_request` | Full Ubuntu PR only | `Project checks` completion |
| `windows-validation.yml`, `windows`, Windows, `schedule` | Full nightly Windows only | Windows validation completion |
| Ubuntu main, manual Windows, former Windows PR, rerun, local or unknown | No timing decision; retain provenance and parity where available | Never substitute for either endpoint |

Group first-attempt green runs by repository, workflow, job, event, platform,
workload, runner image, validation tier, variant and exact verified `Run.kind`.
Compare baseline with optimized within the same group apart from variant.
Never combine `mixed-dependency-only` with `mixed-frontend-only` or with
`cold` or `warm`. For each pattern used in a decision require at least ten
distinct comparable organic runs per group. Report smaller samples
separately as insufficient, without borrowing counts from other groups.
Use only qualifying groups for speedup, pilot trigger and keep/revert timing.
Report naturally cold observations separately with actual counts.
Show unmatched, failed and cancelled counts separately and review all attempts
for instability. A manual validation cannot turn nine nightlies into ten.
Use arithmetic median
(mean of middle two for even samples) and nearest-rank p95 (rank rounded up).
Measure suite elapsed around management pytest, job execution from start to
completion, queue from job creation to start, and event-specific elapsed
from workflow creation to the endpoint above, including queues exactly once.
Never add time between workflows or charge nightly validation to an Ubuntu PR.
Count every billed job of a comparable green workflow once, not just native
and not again per platform. Report runner-minutes by class and normalized
cost using the same documented rates including the Windows multiplier.
Missing timestamps, workload identity, cost basis or parity evidence block a
completed comparison. Do not substitute a combined backend/test step for
management time. Publish only a sanitized final summary and, if needed for
balancing, module names and seconds.

## Separate pilot acceptance contract (not authorized here)

At or below 35 minutes optimized nightly Windows job p95, retain unsplit. Above
35 minutes, present a separate decision only. If authorized in its own PR,
assign whole modules in descending measured duration to the lighter of two
Windows lanes with stable tie-breaking. Flag unknown durations, assign each
new module once and report imbalance; use latest measurements and validate
against the current unsplit inventory after renames or removals. Ubuntu stays
whole. Reject missing, duplicate and empty partitions. Require the union to
match the unsplit and Ubuntu manifests. In each lane demonstrate that startup,
timeout, setup, test, teardown and skip failures fail Windows validation.

Keep only if the queue-inclusive median to `Project checks` improves by at
least 180 seconds, p95 does not regress, total comparable green-run cost rises
by at most 10%, and there are no new flaky failures. Compare with optimized
unsplit. All four must hold; otherwise restore unsplit. Do not infer permission
from an eligible result, buy capacity or make up missing samples. This
historical PR endpoint is unavailable for nightlies: report it as not
applicable and keep unsplit. A new pilot metric needs a separate decision.
