---
feature: 715-short-silence-no-gap
gate: analyze
round: 3
status: answered
---

# Implementation approval

## Q3: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `5f73d35e` for implementation? Approving also confirms four points: up to 1.5 seconds of speech that is really missing is no longer marked or waited for; a gap of exactly 1.5 seconds isn't marked; a request without any transcribed word is waited for and counted as today; and the limit is fixed in the code, not a setting. It also confirms two agent decisions: the existing tests that expect the mark or a wait get gaps above the limit, including the one whose words arrive during the wait (Q1), and the tasks name the step that prepares the browser for the docs check (Q2).

**Recommended:** A, approve. One rule decides the wait, the mark and the log, as the issue asks. In a trial copy outside the repository, a request with a gap of 0.7 seconds reached the agent as plain words and didn't wait, and one with 2 seconds kept its mark. The price is that a caller who is really cut off within the last 1.5 seconds isn't noticed any more. The new field in the log shows how large the gaps are, so you can check the limit with real calls. 15 existing tests need new times, and nothing was measured in `int` yet.

Review the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md) at `5f73d35e`, or only the
[trial and decisions](research.md).

Why it matters: implementation starts once you approve.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q3: A` on the pull request. |
| B | Request changes: comment `@copilot Q3: B` and describe them. |
