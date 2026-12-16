# Implementation Plan: Measure Foundation CI delivery without weakening checks

**Branch**: `copilot/ci-measure-delivery-latency` | **Date**: 2026-12-16 | **Spec**: [#226](spec.md)

## Summary

First reconstruct delivery from Actions history. Then add missing timings
and counts, verify the exact candidate independently of reporting, and
compare draft predictions with actual full runs. Nothing routes or skips
tests. See [research and rejected alternatives](research.md).

```mermaid
flowchart LR
    E[PR including ready / group / main / dispatch] --> F[Foundation CI]
    F --> N[Native Windows and Ubuntu]
    F --> I[Images / Terraform / journey]
    N --> P[Project checks]
    I --> P
    F --> H[Harness checks and Dependency review]
    N -. existing management run .-> B[Optional browser profile from issue 223]
    F -. clocks and observations .-> R[Read-only delivery report]
    P -. result .-> R
    H -. results .-> R
    S[Applicable SDD and independent checks] -. results .-> R
    B -. optional drill-down .-> R
    R --> W[Weekly summary or on-demand output]
```

The report has no path back to a gate. Keep the existing dispatch
trigger intact; no dispatch is needed for this feature.

## Technical Context

Python 3.14 in the locked tools environment, standard library for the
portable reader and counters, existing pytest, unittest, PyYAML, Ruff,
actionlint and documentation checks. GitHub-hosted Windows and Ubuntu,
Actions history and summaries under repository retention, ephemeral
runner files only. No database, new package, cloud resource, Azure quota
or Terraform change. Design for hundreds of runs per day, bounded API
usage and **under 10 seconds added wall time per job**, not on average.

## Constitution Check

Pre-design and post-design checks against [the constitution](../../.specify/memory/constitution.md):

| Principles | Design constraint and validation |
| --- | --- |
| I, IV–VI, VIII, XVII–XVIII | Existing delivery platform only; no runtime, model, UI, infra or live workloads. |
| II, VII, XV | No privileged PR code, secrets, log ingestion or caller data. Validate hostile observations, pin actions to verified release SHAs with version comments, preserve audits and scans. |
| III, IX | Test each interface before wiring it; maintain `docs/testing.md` with interval diagram, commands, limitations and rollback. No reduction in required coverage. |
| X–XI, XIII–XIV, XVI | One dedicated Foundation CI change, gated by human decisions and independent review. No shared defaults, generated assets, #223 artifacts or rule changes. No implementation without approval. |

Only the two named workflow files below are proposed shared assets:
Foundation CI policy and reporting are the purpose of #226, not incidental
edits ([process](../../docs/process.md), “Features that change the harness”).
Keep browser-specific wiring separate. No exception to the constitution
is assumed.

## Project Structure

### Documentation (this feature)

[Data and metrics](data-model.md) · [CLI, observations and impact rules](contracts/delivery.md)
· [Validation guide](quickstart.md). The task breakdown follows design.

### Source Code (repository root)

| Location | Responsibility after approval |
| --- | --- |
| `code/tools/scripts/ci_delivery.py` | Normalize attempts, join signals, calculate and render reports. |
| `code/tools/scripts/ci_observe.py`, `ci.py`, `test_images.py`, `verify_terraform.py`, `run_pester.py` in the same directory | Isolate optional observations from real command exits. |
| `code/tools/scripts/ci_impact.py` | Pure change classification and retrospective comparison. |
| `.github/workflows/ci.yml` | Existing producers, summaries, triggers, concurrency and application gate. |
| `.github/workflows/ci-delivery.yml` | Weekly read-only report only. No browser or validation workload. |
| `code/tools/tests/` | Fixture-based contracts, workflow structure and negative gate tests alongside `test_static_checks.py`. |

## Delivery sequence

### 1. Observations and reports (US1)

Build the offline reader first. For each attempt, map known job and step
names to stable IDs. Use monotonic intervals for work hidden inside a
step (notably backend vs management and image build vs smoke vs scan).
Observe pytest outcomes in the existing invocations, Terraform JSON
summaries, Pester result counts and harness unittest results without
changing discovery, flags, fail-fast behavior or exit codes. Count the
deliberate failure probe separately from real failures. Instrumentation
errors must never turn a failed check green or a successful check red.

Append small, best-effort summaries and one fixed-schema notice per
instrumented job, using `always()` for cleanup when the runner survives.
Do not install tools in cleanup. Skip unavailable producers and retain
outer clocks. Test overhead including finalization; stop rollout on a
budget breach or missing round-trip evidence. Do not time the reporter
as application work. Schedule the same reader on the default branch
weekly with a bounded timeout, pinned checkout without persisted
credentials and only `contents: read`, `actions: read`, `checks: read`.
No PR checkout, cache restore or artifact execution in the reader.

### 2. Candidate validation (US2)

Preserve `opened`, `reopened`, `synchronize`; explicitly add
`ready_for_review`. Keep group `checks_requested`, push to `main` and
validated manual dispatch. Scope replacement to PR runs for the same
number; non-PR keys include event, run ID and attempt so even the third
arrival cannot evict the second. Check same-head transitions and
out-of-order deliveries before rollout. No sleep or path filter.

Keep `Project checks` on `always()` with the four existing application
needs. Validate their named results **and** five distinct full-run
receipts, including one output key per native OS, never a last-writer
matrix value. Derive receipts from checkout's actual commit and the
terminal required step, not the observer. Validate in the existing
aggregator without executing upstream strings. Bind to the current
event, run, attempt and expected checkout SHA. Missing, mismatched,
partial, non-success or malformed evidence fails with fixed job/reason;
if an entire run is cancelled it cannot supply a pass. Require a fresh
full run rather than accepting carried partial reruns.

Proposed boundary: independent checks still block independently; use
their timestamps in the report, not as new `needs`. Verify this reading
of FR-011 in analysis. Preserve existing `Dependency review` behavior
on group/main and validated dispatch, all scan steps, names, limits,
matrix, permissions and required test commands.

### 3. Shadow evidence (US3–US4)

After the timing baseline and #230 catalog alignment, classify only
drafts using a complete snapshot of the event's base and head. Record
the selection in the existing run. Never feed it to triggers, `if`,
`needs`, commands or success conditions. Compare at observed granularity,
not simulated savings from unknown test order. Keep #223 timings nested
and optional. Coordinate edits to `ci.py` and `ci.yml` serially with
#238/#242. No changes to host lifecycle or lane count.

Compare matched organic periods on either side of confirmed upstream
checkpoint adoption (#232). Missing samples remain pending, not evidence
of success. On lost signal or missed failure, retain full execution,
invalidate the pilot recommendation and document immediate restoration
of full execution for any future #241 rollout. If telemetry interferes,
remove the optional observation and schedule, retaining mandatory checks,
fresh ready runs and protected non-PR runs.
