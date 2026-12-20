---
feature: 229-verify-int-rollout
gate: clarify
round: 1
status: open
---

# Open questions: clarify round 1

Reply on [PR #292](https://github.com/PerfectThymeTech/allegro/pull/292) in one
comment starting with `@copilot`. Use the option letters or `yes` to accept a
recommendation. These answers do not authorize implementation, Azure access or a pilot.

## Q1: Scope of this pull request

**Question:** Which part of read-only verification should this PR deliver first? (FR-008)

Why it matters: The repository requires a dedicated PR for shared workflow changes, and the reader needs separate access approval.

**Recommended:** Option A - Deliver the inactive checker and synthetic proof here, with workflow integration in a separate PR. This lets reviewers assess disclosure before access.

| Option | Description |
| --- | --- |
| A | Deliver the inactive checker, safe report, synthetic tests and operator guidance here. Track workflow integration separately. |
| B | Dedicate this PR to the disabled workflow and its request restrictions. Track the checker and report separately as prerequisites to activation. |

Both options retain the full #229 acceptance criteria across linked work. Neither provisions an identity.

## Q2: Reading the report

**Question:** What should a reviewer see first when opening the cited deployment report? (FR-005)

Why it matters: Reviewers need to spot a stale recipient without mistaking missing history or an untested journey for a failed rollout.

**Recommended:** Option A - Lead with the rollout result and deployment reference, then show the evidence for each app together.

| Option | Description |
| --- | --- |
| A | Result, candidate, run and time first; then a table grouped by app with expected and serving images per recipient, followed by history, skipped probes and next steps. |
| B | Candidate, run and time first; then failures and next steps, followed by separate sections for both apps, history and skipped probes. |

## Q3: Who starts a check

**Question:** How should a trusted agent request a check during the authorized pilot? (FR-001)

Why it matters: The choice determines who can initiate a read and whether verification depends on the deployment workflow.

**Recommended:** Option A - Have a maintainer start a protected on-demand check so the agent needs no permission to start privileged work.

| Option | Description |
| --- | --- |
| A | A maintainer starts a protected on-demand check for a reviewed deployment run requested by the agent. |
| B | The agent submits only a deployment run reference for protected dispatch; a maintainer must approve before access. |
| C | Only a trusted deployment hands off a check after an authorized apply; agents request the resulting report, not a new read. |

## Q4: Failed deployment checks

**Question:** Should a confirmed successful apply still qualify for observation if a later environment check fails? (FR-001)

Why it matters: The deployment can change what serves traffic even when its final check fails.

**Recommended:** Option A - Allow a confirmed apply for diagnosis while keeping any later failure visible. The observation cannot turn a failed deployment green.

| Option | Description |
| --- | --- |
| A | Allow the latest independently confirmed apply even if a later check failed. Keep that failure visible and separate from the observation. |
| B | Require the entire deployment run to succeed. Treat a failed run as ineligible, without falling back to an older success. |

Both options reject plan-only, destroy, unconfirmed or superseded attempts, even if their image references match.
