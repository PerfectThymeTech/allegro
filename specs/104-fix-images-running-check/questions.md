---
feature: 104-fix-images-running-check
gate: clarify
round: 2
status: answered
---

# Open questions: clarify round 2

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

Round 1 (Q1: A, Q2: B, Q3: A) is integrated in `spec.md` (FR-003, FR-004,
FR-006, FR-008, and the new FR-009). One point in the round 1 answer to Q2
remains open.

## Q1: Where the five-minute rollout window starts

**Question:** When `images-running` waits for traffic to move to the expected reference, should it share the five-minute window that `revisions-healthy` already started, or get a five-minute window of its own? (FR-009)

Why it matters: `revisions-healthy` starts its own five-minute wait when it
begins, and `images-running` runs right after it, so this decides the
longest a failing deployment check can wait (about five or about ten minutes)
and which timings the regression tests prove.

**Recommended:** Option A: SC-012 of `specs/004-int-environment-setup`
already expects both applications healthy within five minutes of the
deployment, and in single-revision mode traffic moves as soon as the newest
revision is ready, which `revisions-healthy` has just waited for; sharing the
window keeps the check's total rollout wait at five minutes, as "only within
the existing window" suggests.

| Option | Description |
| --- | --- |
| A | Shared: `images-running` waits only until the window that `revisions-healthy` started ends; if that window is over, it reads once and decides. The total rollout wait stays at most five minutes |
| B | Own window: `images-running` waits up to five minutes from when it starts, so a failing check can wait up to about ten minutes in total |
| Short | Provide a different short answer (<=5 words) |
