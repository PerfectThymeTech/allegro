# Implementation Plan: Measure Foundation CI delivery without weakening checks

**Branch**: `copilot/ci-measure-delivery-latency` | **Revised**: 2026-12-17 | **Spec**: [#226](spec.md)

## Summary

First reconstruct delivery from Actions history. Then add missing timings
and counts, verify the exact candidate independently of reporting, and
compare draft predictions with actual full runs. Nothing routes or skips
tests. See [research and rejected alternatives](research.md).

```mermaid
flowchart LR
    E[PR including ready / group / main / dispatch] --> F[Foundation CI]
    F -. run requested .-> K[Trusted default-branch controller]
    M[GitHub run and PR metadata] -->|Verify then recheck| K
    K -->|Cancel by ID only| O[Proven older Foundation run on same PR]
    F --> N[Native Ubuntu]
    F -->|Before 253 only| L[Native Windows]
    L --> P
    F --> I[Images / Terraform / journey]
    N --> P[Project checks]
    I --> P
    F -->|Once integrated| G[Candidate history from PR 235]
    G --> P
    F --> H[Harness checks and Dependency review]
    X[After 253: nightly or manual Windows] -. separate diagnostics .-> R
    X -. nightly only for profiling decisions .-> B[Optional profile from PR 238]
    N -. existing PR management run .-> B
    F -. clocks and observations .-> R[Read-only delivery report]
    P -. result .-> R
    H -. results .-> R
    S[Applicable SDD and independent checks] -. results .-> R
    B -. optional drill-down .-> R
    R --> D[Validated short-lived slices]
    D --> W[Weekly summary]
    R --> C[On-demand output]
```

The report has no path back to a gate. Keep the existing dispatch
trigger intact; no dispatch is needed for this feature.

## Technical Context

Python 3.14 in the locked tools environment, standard library for the
portable reader and counters, existing pytest, unittest, PyYAML, Ruff,
actionlint and documentation checks. GitHub-hosted Windows and Ubuntu,
Actions history and summaries under repository retention, ephemeral
runner files and short-lived reporting-only artifacts. No database, new package, cloud resource, Azure quota
or Terraform change. Design for hundreds of runs per day, bounded API
usage and **under 10 seconds added wall time per job**, not on average.

## Constitution Check

Pre-design and post-design checks against [the constitution](../../.specify/memory/constitution.md):

| Principles | Design constraint and validation |
| --- | --- |
| I, IV–VI, VIII, XVII–XVIII | Existing delivery platform only; no runtime, model, UI, infra or live workloads. |
| II, VII, XV | No privileged PR code, secrets, log ingestion or caller data. Validate hostile observations, pin actions to verified release SHAs with version comments, preserve audits and scans. |
| III, IX | Test each interface before wiring it; maintain `docs/testing.md` with interval diagram, commands, limitations and rollback. No reduction in required coverage. |
| X–XI, XIII–XIV, XVI | Enhanced track: candidate trust, cancellation authority and recurring runner/API costs. Require independent domain review and renewed approval. No shared defaults, generated assets or rule changes. |

**Ownership and approval.** #236 owns the tools, offline contracts, tests
and documentation. Workflow paths below describe integration targets, not
edits in this PR. CI maintainers coordinate dedicated changes through #232,
with their own issues, ledgers, review and approval against this design.
Keep optional capabilities off until separately authorized. Do not count a
handoff as delivered: link the reviewed revisions and acceptance evidence
in the ledger before closing the corresponding tasks. #253 owns Windows
scheduling, #235 owns history and #238 owns profile wiring.

Before renewed approval record independent CI/check policy, Actions
security, runner cost and affected producer owners' reviews against the
revised design. Check stale proof, untrusted inputs and cancellation races
against the controls below. Budget collection and overlapping runs explicitly:
on quota pressure defer reporting; on uncertain cancellation pay for overlap
rather than lose a result. No Azure, Terraform or call-path changes.

## Project Structure

### Documentation (this feature)

[Data and metrics](data-model.md) · [CLI, observations and impact rules](contracts/delivery.md)
· [Validation guide](quickstart.md). The task breakdown follows design.

### Source Code (repository root)

| Location | Responsibility after approval (workflow rows are separate PRs) |
| --- | --- |
| `code/tools/scripts/ci_delivery.py` | Normalize attempts, join signals, calculate and render reports. |
| `code/tools/scripts/ci_observe.py`, `ci.py`, `test_images.py`, `verify_terraform.py`, `run_pester.py` in the same directory | Isolate optional observations from real command exits. |
| `code/tools/scripts/ci_impact.py` | Pure change classification and retrospective comparison. |
| `.github/workflows/ci.yml` | Existing producers, summaries, triggers, concurrency and candidate gate. |
| `.github/workflows/ci-delivery.yml` | Bounded read-only collection and weekly reporting. No browser or validation workload. |
| `.github/workflows/ci-cancel.yml` | Trusted default-branch controller, separate from validation and reporting. |
| `code/tools/scripts/ci_cancel.py` | Standard-library GitHub metadata checks and targeted cancellation for the controller only. |
| `code/tools/tests/` | Fixture-based contracts, workflow structure and negative gate tests alongside `test_static_checks.py`. |

## Delivery sequence

### 1. Observations and reports (US1)

Build the offline reader first. Preserve the historical mappings. For
each landed workflow revision verify its actual file blob and event set
against the [four inventory cases](contracts/delivery.md#candidate-inventory)
before registering it. Replay unknown revisions after verification; never
promote a proposed digest or silently pool unlike runs. For each attempt, map known job and step
names to stable IDs. Use monotonic intervals for work hidden inside a
step (notably backend vs management and image build vs smoke vs scan).
Observe pytest outcomes in the existing invocations, Terraform JSON
summaries, Pester result counts and harness unittest results without
changing discovery, flags, fail-fast behavior or exit codes. Count the
deliberate failure probe separately from real failures. Instrumentation
errors must never turn a failed check green or a successful check red.

Each producer that executes must append a sanitized summary and a
fixed-schema notice. Use `always()` for cleanup when the runner survives.
Do not install tools in cleanup. Start from the run list, not notices:
retain even a cancelled run with zero jobs. Mark missing producer data
unavailable and distinguish not-started from interrupted work. Failed
emission is a telemetry gap, not a change in test status. Measure all
overhead including finalization. Do not count reporting as application work.

On the default branch schedule bounded [collection slices](contracts/delivery.md#incremental-collection)
and a weekly reduction using the same normalization and metrics as the CLI.
Check gaps and newer attempts before closing each window. Only this
reporting workflow stores sanitized slices; never change Foundation CI
permissions, upload diagnostics or trigger tests for collection. Use a
bounded timeout, pinned actions, checkout without persisted credentials
and only `contents: read`, `actions: read`, `checks: read`. Never check
out a PR, restore its cache or execute artifact content in the reader.

### 2. Candidate validation (US2)

Preserve `opened`, `reopened`, `synchronize`; explicitly add
`ready_for_review`. Keep group `checks_requested`, push to `main` and
validated manual dispatch. Remove shared replacement groups for **all**
Foundation runs: even a pending ready run can otherwise be displaced
before its first step. Each ready event starts a fresh full suite, even
on the same SHA. No sleep, path filter or dependency on cancellation.

Use a separate `workflow_run` controller on `requested` for `Foundation CI`.
Only its cancellation job gets `actions: write`, with `contents: read`
and `pull-requests: read` for the trusted script and metadata. Default
all other permissions to none. Keep Foundation and reporter permissions
unchanged. Use a pinned checkout of just the controller script at the
event's default-branch `github.sha`, without persisted credentials.
Never check out PR code, restore caches, consume artifacts or run input
from the triggering workflow. Pass only the numeric run ID as data.

Apply the [PR cancellation contract](contracts/delivery.md#pr-cancellation)
under a bounded job timeout. Recheck GitHub evidence immediately before
targeting each older ID. On uncertainty, errors or controller outage,
allow overlap. Disabling this controller must leave every validation
intact. It cannot supply a gate result or dispatch a replacement.

Keep `Project checks` on `always()`. Use the reviewed [candidate inventory](contracts/delivery.md#candidate-inventory)
for that workflow revision and event, never just the jobs returned. The
core is Ubuntu native, images, Terraform and journey. Require the Windows
matrix leg only before #253. Its separate nightly/manual workflow never
feeds this gate. Independently, from #235 require
the existing `candidate-history` job as another direct dependency. Do not
create or rerun its origin scan. Verify each named result and one distinct
full-run receipt per required job or leg even on drafts,
including one output key per applicable native OS, never a last-writer
matrix value. Derive receipts from checkout's actual commit and the
terminal required step, not the observer. Validate in the existing
aggregator without executing upstream strings. Bind to the current
event, run, attempt and expected checkout SHA for that job. Missing, mismatched,
partial, non-success or malformed evidence fails with fixed job/reason;
if an entire run is cancelled it cannot supply a pass. Require a fresh
full run rather than accepting carried partial reruns.

`Project checks`, `Harness checks`, `SDD gates` and `Dependency review`
remain independent. Report the [last applicable result](data-model.md#cohorts-and-calculations)
by event without dependencies between top-level checks. Preserve existing `Dependency review` behavior
on group/main and validated dispatch, all scan steps, names, limits,
applicable platforms, permissions and required test commands.

### 3. Shadow evidence (US3–US4)

After testing the timing path and coordinating bucket IDs with #230,
classify drafts using a complete snapshot of the event's base and head.
Each draft producer must record a selection. If it never executes,
retain the run without a prediction; exclude unknown comparisons. Never
feed the selection to triggers, `if`,
`needs`, commands or success conditions. Compare at observed granularity,
not simulated savings from unknown test order. Follow the [profile handoff](contracts/delivery.md#optional-producer-data);
keep #238 detail nested and optional. Coordinate changes serially with
#238/#242. No changes to host lifecycle or lane count.

### 4. Acceptance and rollout

Before merge, require simulated-quota weekly parity with fixtures, a
separate check against available organic history, measured overhead under
10 seconds per job and full-suite evidence on the candidate. No synthetic
result counts as live evidence. Do not wait for a new `main` cohort to
implement or test shadow reporting.

After merge, CI maintainers under #232 verify actual weekly execution,
at least 30 comparable organic runs per event class and matched periods
around confirmed upstream checkpoint batching before considering #241.
Missing samples stay provisional. On lost signal or missed failure, retain full execution,
invalidate the pilot recommendation and document immediate restoration
of full execution for any future #241 rollout. If telemetry interferes,
remove the optional observation and schedule, retaining mandatory checks,
fresh ready runs and protected non-PR runs.
