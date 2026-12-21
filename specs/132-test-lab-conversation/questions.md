---
feature: 132-test-lab-conversation
gate: analyze
round: 2
status: open
---

# Test Lab: fixture-only intent and review timing

[Pass 1 Q1 B](https://github.com/PerfectThymeTech/allegro/pull/294#issuecomment-7897505061)
requested changes only. Pass 2 found no unresolved design findings at
[1517320](https://github.com/PerfectThymeTech/allegro/commit/1517320553b36d49ce33b76c5732f80c24e93d16).
The [checklist](checklists/requirements.md) is complete (16/16).
**No review is deferred. No implementation has started.**

## Q1: One bounded decision

**Question:** Do you approve implementing only the synthetic fixture at
1517320 and explicitly defer both independent domain design reviews under
Constitution X, requiring completion before first activation or any affected
live operation, whichever comes first?

**Recommended:** A only for the reversible, test-only design. If isolation
or rollback is uncertain, choose B and retain both reviews before approval.

**Intent:** The [spec](spec.md), [plan](plan.md#constitution-check) and
[11 tasks](tasks.md) cover three keyboard journeys: Text, simulated Voice
and safe replacement. One channel per session. Announce new words once
after one second without new text or sooner on speaker change or end.
Use only authorized names or a neutral label. Stop media promptly; require
confirmed cleanup for End or replacement. Keep only the authorized read-only
ended view and purge on replacement, departure or revocation.

**Exception proposed:** The opt-in local host and candidate stay outside
release packages. Before merge require [inactivity proof](quickstart.md#inactivity-before-merge)
for every shipped registry and environment, including the `int` shell,
through upgrade and rollback. CI and independent PR reviews are not deferred.
Stop and reassess if the boundary changes.

If deferred, the independent privacy/security and management page owners
must review the resulting revision and resolve blockers **before** either
trigger, including affected live planning, provisioning, deployment or
qualification. Record decisions and redacted evidence in
[#299 under #132](https://github.com/PerfectThymeTech/allegro/issues/299).
No live binding, recording, new retention, deployment, activation, release
or merge is authorized by this decision.

| Option | Description |
| --- | --- |
| A | `@copilot approve 1517320 fixture only; explicitly defer both domain reviews as proposed in #299 and pass 2 Q1` — starts fixture implementation. |
| B | `@copilot pass 2 Q1: B` — retain pre-approval reviews or describe changes. Implementation stays blocked. |

Reply once on [PR #294](https://github.com/PerfectThymeTech/allegro/pull/294).
A bare approval does not defer reviews. Without explicit deferral, link
both independent decisions on the revision before approving.
