---
feature: 132-test-lab-conversation
gate: analyze
round: 2
status: answered
---

# Test Lab: fixture-only intent and review timing

[Pass 1 Q1 B](https://github.com/PerfectThymeTech/allegro/pull/294#issuecomment-7897505061)
requested changes only. Pass 2 found no unresolved design findings at
[1517320](https://github.com/PerfectThymeTech/allegro/commit/1517320553b36d49ce33b76c5732f80c24e93d16).
The [checklist](checklists/requirements.md) is complete (16/16).

## Q1: One bounded decision

**Question:** Do you approve implementing only the synthetic fixture at
1517320 and explicitly defer both independent domain design reviews under
Constitution X, requiring completion before first activation or any affected
live operation, whichever comes first?

**Answer: A.** [@marvinbuss approved](https://github.com/PerfectThymeTech/allegro/pull/294#issuecomment-7897734046)
the fixture-only spec, plan and T001–T011 at 1517320 and explicitly deferred
both independent domain design reviews under Constitution X. Stop and
reassess if isolation or rollback is uncertain.

**Intent:** The [spec](spec.md), [plan](plan.md#constitution-check) and
[11 tasks](tasks.md) cover three keyboard journeys: Text, simulated Voice
and safe replacement. One channel per session. Announce new words once
after one second without new text or sooner on speaker change or end.
Use only authorized names or a neutral label. Stop media promptly; require
confirmed cleanup for End or replacement. Keep only the authorized read-only
ended view and purge on replacement, departure or revocation.

**Approved exception:** The opt-in local host and candidate stay outside
release packages. Before merge require [inactivity proof](quickstart.md#inactivity-before-merge)
for every shipped registry and environment, including the `int` shell,
through upgrade and rollback. CI and independent PR reviews are not deferred.
Stop and reassess if the boundary changes.

The independent privacy/security and management page owners
must review the resulting revision and resolve blockers **before** either
trigger, including affected live planning, provisioning, deployment or
qualification. The Test Lab page owner records decisions, redacted evidence
and blocker resolution in
[#299 under #132](https://github.com/PerfectThymeTech/allegro/issues/299).
No live binding, recording, new retention, deployment, activation, release
or merge is authorized by this decision.
