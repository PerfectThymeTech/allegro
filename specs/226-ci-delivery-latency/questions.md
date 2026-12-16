---
feature: 226-ci-delivery-latency
gate: clarify
round: 1
status: open
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: B, Q2: yes, Q3: 15 minutes`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question, or
`accept Qn: <reason>` to accept a LOW or MEDIUM analyze finding as a known risk.

## Q1: Shadow mode or enforcement

**Question:** Should this feature stop at shadow mode for draft pull requests, where the selection is only recorded and the full suite still runs and decides, or should it also enforce the selection on drafts? (FR-016)

Why it matters: Enforcement is the only part that saves draft runner time, but the issue asks to compare selections with full results before enforcing, and an enforced selection that misses a failure weakens feedback.

**Recommended:** Option A: the issue requires a comparison before enforcement, so this feature delivers the evidence; enforcement becomes a separate, reviewed change once the pilot shows no missed failures.

| Option | Description |
| --- | --- |
| A | Shadow mode only. Drafts keep running the full suite; enforcement is a later issue decided on the pilot's evidence |
| B | Shadow mode plus an enforcement switch that is off by default; a maintainer turns it on after the pilot without a code change |
| C | Enforce the selection on drafts now, with the full suite still on ready, merge-queue and `main` runs |
| Short | Provide a different short answer (<=5 words) |

## Q2: Ready for review with an unchanged head

**Question:** When a draft pull request is marked ready for review without a new commit, should Foundation CI always run the complete suite again, or may it reuse an existing complete full-suite pass for the identical head commit? (FR-010)

Why it matters: Always re-running is the simplest way to guarantee that no draft result satisfies a merge gate, but in shadow mode drafts already run the full suite, so a re-run costs one extra complete run per pull request.

**Recommended:** Option A: it gives a single, easily audited rule (every ready event has its own complete run), works the same once drafts are tiered, and the cost is one run per pull request.

| Option | Description |
| --- | --- |
| A | Always run the complete suite on the ready-for-review event, even for an unchanged head |
| B | Reuse a complete, passing, non-draft-tiered full-suite run of the identical head; run the suite only when none exists |
| C | Always run, but cancel the still-running draft run of the same head when the ready run starts |
| Short | Provide a different short answer (<=5 words) |

## Q3: Cancelling superseded main and merge-queue runs

**Question:** Should a newer commit on `main` (or a newer merge-queue group) still cancel the run in progress for the previous one, as it does today for every reference? (FR-009, SC-006)

Why it matters: Today every reference shares one cancel-in-progress group, so a quick second push to `main` leaves the first commit without a complete result, which conflicts with "the complete suite for every push to `main`" and hides which commit broke `main`.

**Recommended:** Option A: `main` results attribute breakages to a commit and are few, so keeping them is worth the minutes; pull request revisions stay cancellable because the newer head supersedes them.

| Option | Description |
| --- | --- |
| A | Never cancel `main` and merge-queue runs; keep cancelling superseded pull request runs |
| B | Keep today's behaviour for every event; the report shows cancelled `main` time separately |
| C | Never cancel `main` runs; keep cancelling superseded merge-queue groups and pull request runs |
| Short | Provide a different short answer (<=5 words) |

## Q4: How the delivery report reaches maintainers

**Question:** How should maintainers get the delivery report: by running an on-demand command over a chosen period, from a scheduled workflow that publishes it, or both? (FR-008)

Why it matters: It decides whether the baseline accumulates without anyone acting, how long timing records must be retained, and whether a new workflow with read access to the run history is added.

**Recommended:** Option A: an on-demand command plus a per-run summary on each Foundation CI run adds no new scheduled workflow or stored data, and the run history already keeps the job timings it needs.

| Option | Description |
| --- | --- |
| A | On-demand maintainer command over a period, plus a short timing summary on every Foundation CI run |
| B | Scheduled weekly workflow that publishes the report (for example as a run summary and artifact), plus the per-run summary |
| C | Both A and B |
| Short | Provide a different short answer (<=5 words) |

## Q5: What the report shows at a glance

**Question:** Which structure should the delivery report and its documentation follow so that a reader sees where the time goes at a glance?

Why it matters: The report and the updated testing documentation (with a Mermaid diagram) are this feature's visual output, and their layout decides which question a maintainer answers first: queueing versus execution, or which phase is slow.

**Recommended:** Option A: it answers the issue's first question (queue versus execution per event class) on top, then drills into phases and the shadow comparison, and the diagram shows where each measured interval starts and ends.

| Option | Description |
| --- | --- |
| A | Top: one table per event class (pull request, merge queue, `main`) with median and p95 queue time, execution time, time to last required result, runner minutes and cancelled share. Then a phase table per job, then the shadow-selection comparison. Docs add a Mermaid timeline from run creation through queue, phases and `Project checks` |
| B | One flat table per run (newest first) with every field, followed by the aggregates; no diagram |
| C | Aggregates by job first (each job's queue, phases and minutes across all events), then per event class; Docs add a flowchart of jobs and their dependencies |
| Short | Provide a different short answer (<=5 words) |
