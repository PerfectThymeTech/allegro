---
feature: 287-records-qualification
gate: analyze
round: 12
status: answered
---

# Open questions: analyze round 12

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions.

The [2026-12-21 dependency decision](spec.md#session-2026-12-21) (3 ms turn
budget, mandatory production-representative qualification before activation)
reopened the design after [design 0883c70](https://github.com/PerfectThymeTech/allegro/tree/0883c70cac42ac2160ce3b41d5d69b2bccb7b877/specs/287-records-qualification)
passed analysis. Analysis pass 12 found two findings. P1 (the
production-representative result had no defined format) is corrected: #287
builds a refuse-only gate, and follow-up F4 adds the verifier with the policy
entry. P2 needs your decision.

## Q1: Where the production-representative run may enable recording

**Question:** How may the mandatory production-representative qualification turn recording on without itself being an activation? (P2, MEDIUM)

Why it matters: Measuring added latency needs recording on somewhere, but
FR-008 allows enabling only through an authorized activation, which now
requires that very result. As written, activation can never happen.

**Recommended:** Option A: smallest change that keeps the prerequisite
satisfiable and keeps enforcement at the activation boundary.

| Option | Description |
| --- | --- |
| A | FR-009 and plan F4 state that the run may enable recording only in an isolated test deployment (Constitution VIII: isolated state, synthetic data, no caller audience, cleanup shown), created by the workflow the activation policy names and never in a checked-in environment. It binds to the candidate's digest and configuration fingerprint as inputs. T001 inventories that workflow once F4 adds it. |
| B | Allow one designated non-production checked-in environment to enable recording for the measurement without the production-representative result. This weakens the accepted "mandatory before activation" rule. |
| C | Leave it to F4 and record that F4 may reopen #287's FR-008 and FR-009. |
| Short | Provide a different short answer (<=5 words) |
