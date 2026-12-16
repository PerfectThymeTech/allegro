---
feature: 223-browser-test-profiling
gate: clarify
round: 2
status: open
---

# Open questions: clarify round 2

Round 1 was answered by @marvinbuss in [PR #238](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7778368235). The complete answers are recorded in the specification's Clarifications section.

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

## Q1: Compliant delivery of reporting workflow changes

**Question:** How should the reporting workflow changes be delivered given that the constitution requires shared `.github/` assets to change only in dedicated pull requests? (FR-021)

Why it matters: The requested reporting changes in this feature PR conflict with Constitution XIII, which takes precedence over the shared-file guidance in `docs/process.md`.

**Recommended:** Option A: retain reporting and optimization in this feature while a coordinated dedicated PR delivers the workflow change without weakening required checks.

| Option | Description |
| --- | --- |
| A | Deliver the reporting workflow changes in a separate dedicated PR, coordinated with #236; this feature PR delivers the reporting and optimization outside shared assets |
| B | Pursue a separate constitution amendment first; only if it is ratified and permits the change, put the reporting workflow change in this feature PR |
| Short | Provide another constitution-compliant delivery route |

The separate Windows lane PR remains as already answered. No implementation or workflow dispatch is authorized by answering this question.

## Round 1: answered

### Q1: Delivering the CI workflow change

**Question:** Should the changes to `.github/workflows/ci.yml` that this feature needs (publishing the timing report and, if piloted, the extra Windows lane wired into `Project checks`) land in this feature's pull request? (FR-021)

Why it matters: `.github/` is a shared asset (Constitution XIII), so the answer decides whether this pull request can deliver the reporting and pilot end to end or must wait for a separate one.

**Recommended:** Option A: `docs/process.md` ("Features that change the harness") allows a feature to change a shared file when its approved plan and tasks name it, and feature #124 (PR #188) already changed `ci.yml` that way; the lane change is the feature itself.

| Option | Description |
| --- | --- |
| A | In this pull request: the plan and tasks name `ci.yml`, and review covers it with the rest of the feature |
| B | Separate dedicated pull request: this one delivers instrumentation, report, optimization and the partitioning tooling; a follow-up PR wires them into `ci.yml` |
| C | Reporting in this pull request, the pilot lane in a separate dedicated pull request |
| Short | Provide a different short answer (<=5 words) |

### Q2: Rule for keeping or reverting the pilot lane

**Question:** Which measurable rule should decide whether the extra Windows lane is kept after the pilot, rather than restoring the single Windows lane? (FR-017)

Why it matters: The issue says to retain the unsplit path "if contention, flakiness or cost offsets the gain"; without numbers, the keep-or-revert outcome can't be tested or agreed in advance.

**Recommended:** Option B: a 20% gain in queue-adjusted p95 is clearly beyond run-to-run noise on these runners, the 1.5× cap reflects that a two-lane split repeats setup on both runners, and zero tolerance for new flaky failures follows the issue's "no retry-to-green".

| Option | Description |
| --- | --- |
| A | Keep if queue-adjusted Windows p95 improves by at least 10%, Windows runner-minutes grow by at most 1.25×, and no partition shows a failure that passes on rerun of the same commit |
| B | Keep if queue-adjusted Windows p95 improves by at least 20%, Windows runner-minutes grow by at most 1.5×, and no partition shows a failure that passes on rerun of the same commit |
| C | Keep only if queue-adjusted Windows p95 falls to 35 minutes or less, with no limit on runner-minutes, and no flaky partition failures |
| D | No fixed rule: the agent reports the figures and a maintainer decides in the pull request |
| Short | Provide a different short answer (<=5 words) |

### Q3: What the timing report shows first

**Question:** How should the timing report and the testing documentation's CI lane diagram be structured, and what should a reader see at a glance? (FR-003, FR-020)

Why it matters: The report is read in the CI run summary on any device and drives the module balancing, and the diagram documents which lanes block `Project checks`; their layout decides whether the slowest work is obvious without opening raw data.

**Recommended:** Option A: the issue asks to rank modules, so a ranked module table with the phase breakdown answers "where does the time go" immediately, while the machine-readable file serves balancing and comparison.

| Option | Description |
| --- | --- |
| A | Run summary: one header line (platform, run kind cold/warm, total suite time, outcome counts), then modules ranked by elapsed time with columns for compilation, readiness, browser startup, test setup, call, teardown and cleanup, then the ten slowest tests; a machine-readable file with the same data is attached. Diagram: a flowchart of jobs (Ubuntu native, Windows lane or lanes, other jobs) with arrows into `Project checks`, partitions labelled with their modules |
| B | Run summary: totals per phase across the whole suite first, then the ranked module table; same file and diagram as A |
| C | Machine-readable file only, no run summary; diagram as A |
| Short | Provide a different short answer (<=5 words) |

### Q4: Where reports are kept

**Question:** Where should timing reports and the benchmark summary be kept, and for how long? (FR-003, FR-016)

Why it matters: Module balancing and the keep-or-revert decision need earlier measurements, and committed data must stay free of sensitive values and reviewable.

**Recommended:** Option A: CI artifacts keep each run's data without growing the repository, while the one committed duration table (module names and seconds only) makes partition changes reviewable and reproducible.

| Option | Description |
| --- | --- |
| A | Each run attaches its report as a CI artifact (default retention) and writes the summary to the run page; the measured module durations used for balancing and the final benchmark summary are committed in this feature's directory and the docs |
| B | CI artifacts and run summaries only; balancing reads durations from recent artifacts at run time |
| C | Committed only: reports are copied into the repository after each benchmark |
| Short | Provide a different short answer (<=5 words) |

### Q5: How benchmark runs are obtained

**Question:** How should the runs behind the medians and p95 figures be collected for each variant (baseline, optimized, and the pilot if run), cold and warm? (FR-010, FR-016)

Why it matters: A Windows native run costs about 37 minutes at the Windows billing rate, so the number and kind of runs set both the confidence in the figures and the extra runner cost.

**Recommended:** Option A: ten dispatched runs per variant give a usable p95 at a bounded, known cost, and dispatching on the same commits keeps workloads comparable; cold runs are a few deliberate cache-less runs because every normal run is warm.

| Option | Description |
| --- | --- |
| A | Dispatched runs on the pull request: 10 warm and 3 cold runs per variant and platform, on commits that do not change the management suite; the 38 sampled Dec 15–16 runs serve as the historical baseline check |
| B | Organic runs only: use the existing sampled runs as baseline and the next 10 or more pull request runs per variant after each change, with no extra dispatches; cold runs only when caches miss naturally |
| C | Dispatched runs with 20 warm and 5 cold per variant and platform for tighter p95 figures, accepting roughly twice the runner cost of A |
| Short | Provide a different short answer (<=5 words) |
