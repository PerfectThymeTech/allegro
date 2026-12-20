---
feature: 287-records-qualification
gate: clarify
round: 1
status: open
---

# Open questions: clarify round 1

Reply on [PR #291](https://github.com/PerfectThymeTech/allegro/pull/291)
with `@copilot` and one choice per question. These decisions do not authorize
implementation, a live trial, deployment or activation.

## Q1: Outstanding timing work

**Question:** Once both replacement controls are enforced, how should the inactive PR handle the still-open timing task T065? (FR-001)

Why it matters: The [merge check](../../.specify/extensions/agentic/scripts/python/gates.py#L342-L346) rejects every unchecked task, even if timing no longer blocks CI.

**Recommended:** Option A - Keep the existing merge rule and track the outstanding obligation explicitly under a separate activation issue. The owners of #118 must approve and record that change there; #287 cannot edit their tasks.

| Option | Description |
| --- | --- |
| A | After enforcement, require a human-approved handoff from #118 to a linked activation issue retaining T065's identity, owner, evidence and deadline. Never mark it passed on transfer. |
| B | Keep T065 unchecked in #118 and keep that PR blocked until it passes, even after enforcement. |

## Q2: Operator decision diagram

**Question:** How should the runbook show which checks permit an inactive merge and which permit activation? (FR-010)

Why it matters: An operator must see at a glance that a successful merge does not authorize recording.

**Recommended:** Option A - Separate the two decisions visually and show the safe return to off.

| Option | Description |
| --- | --- |
| A | Two parallel lanes: inactive merge proof and activation verification. Show the separate human decision after verification and failure arrows to stop or rollback. |
| B | One top-to-bottom flow branching on intended effects, with independent stop, safe-off and authorized activation outcomes. |

## Q3: Proving integration before the runtime merges

**Question:** What should demonstrate that both controls work with the real conversation-records feature while its PR is still open? (FR-001)

Why it matters: The [caller benchmark](https://github.com/PerfectThymeTech/allegro/blob/5f12db663b11766a830586b8f1d9ea5ecf90cbf2/code/backend/tests/load/test_record_capacity.py) and recording settings are not yet on the default branch, so fixtures alone cannot prove coverage.

**Recommended:** Option A - Exercise both sides together offline without giving candidate code delivery credentials. This proves enforcement, not passing performance.

| Option | Description |
| --- | --- |
| A | Require an isolated rehearsal against pinned revisions of both PRs, then confirm the enforced checks on the updated #182 candidate before moving timing. |
| B | Require the runtime and benchmark to land first under all original checks; verify #287 against the landed revision before moving timing. |

## Q4: Candidate identity

**Question:** May the runtime image and deployment settings come from different commits if qualification covers their exact combination? (FR-007)

Why it matters: [Environments pin published images](../../docs/runbooks/image-publishing.md#one-time-copy-of-the-int-tags), so checking the deployment commit alone can qualify the wrong runtime.

**Recommended:** Option A - Identify both revisions and verify the actual image and settings together. This accommodates existing pins without letting evidence follow a changed candidate.

| Option | Description |
| --- | --- |
| A | Allow distinct revisions only with proof for that exact runtime image, source and deployment configuration together. |
| B | Require a single source commit for runtime and deployment settings as well as proof of the exact image and configuration. |

Use the option letters or `recommended` for each choice. Explain any
alternative in the same comment.
