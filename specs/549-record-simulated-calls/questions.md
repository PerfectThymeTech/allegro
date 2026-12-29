---
feature: 549-record-simulated-calls
gate: clarify
round: 1
status: answered
presentation_id: P549C1
---

# Open questions: clarify round 1

**Presentation ID: P549C1**

Three decisions need a person before the plan can start. Answer all of them in one comment on the
pull request that starts with `@copilot`, for example `@copilot P549C1 Q1: A, Q2: B, Q3: yes`.
`yes` accepts the recommendation. Questions that you leave out stay open.

```json
{"presentation": {"gate": "clarify", "revision": "commit:ae020bdb05c396f1687a9b7b023d881ba10978af", "presentation_id": "P549C1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}}
```

## Ready

## Q1: End of the rule "never recorded"

**Question:** May calls of simulated callers be recorded when their starter chooses it, although #363 decided that their sound is never kept? (FR-003)

Why it matters: The issue says that the runtime already accepts such recordings. It doesn't: it refuses the whole call, because #363 decided so in its Q2. Without a yes, this feature can't be built.

**Recommended:** Option A: Both sides are generated voices, the starter chooses it each time, and the recording is gone after 30 days. Only as much of the refusal goes as the feature needs.

| Option | Description |
| --- | --- |
| A | Yes, for one call and for Quality runs. The runtime accepts a recording on the side that answers the call and still refuses it on the side of the simulated caller |
| B | Yes, but only for one call on the Simulated callers page. Quality runs stay without recordings |
| C | No, the rule stays. This issue is closed without code |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-002](spec.md#functional-requirements), [FR-003](spec.md#functional-requirements), [FR-009](spec.md#functional-requirements), [FR-011](spec.md#functional-requirements). Sources: [Q2 of spec 363](../363-voice-callers/spec.md#clarifications), [the refusal in the runtime](../../code/backend/src/caller_runtime/adapters/identity.py).
Scope, premises and consequences: Voice calls of simulated callers in environments that record. The runtime refuses a simulated call that asks for a recording. Q2 of spec 363 decided that the sound is never kept. Recording exists only in int. A small change in the runtime comes first, and the signed permit names the starter, so that they own the recording and can delete it. The pages and documents that say never are corrected. Real callers and production stay excluded.

## Q2: Recordings of a run on a draft

**Question:** Who can play the recordings of a Quality run on a draft, which only its starter can open? (FR-007)

Why it matters: The agent speaks texts of an unpublished draft in these calls. Every tester and editor can play a recording of a run if they know its ID.

**Recommended:** Option A: The issue keeps the rules for listening, and nobody else gets to see the ID, which is long and random.

| Option | Description |
| --- | --- |
| A | The rules stay. Only the starter sees the player, because only they can open the run. The server would still play it for a tester or editor who knows the ID |
| B | The server also refuses everybody except the starter. This changes the rules for listening and needs one more check for each playback |
| C | Calls of a run on a draft are never recorded. The choice is offered only for the live version |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-007](spec.md#functional-requirements). Source: [rules for recordings](../../docs/security.md#test-voice-recordings).
Scope, premises and consequences: Quality runs on a draft; runs on the live version are open to testers and editors anyway. Only its starter can open a run on a draft. The rules for listening check the role, not the run. The ID appears only in the result and in records for operators. With A, no rule changes. B is stricter and adds work to the server. C leaves out the runs that test a change before it is published.

## Q3: Reviews of security and privacy

**Question:** May an independent review agent review security and privacy on the finished code, before the feature is deployed to int? (Assumptions)

Why it matters: The feature changes who can be recorded and heard, so the constitution asks for these reviews before the code, unless a person defers them.

**Recommended:** Option A: It is how #513 was handled. The constitution allows it while one person uses int with made-up data, and merging alone deploys nothing.

| Option | Description |
| --- | --- |
| A | Yes. It reads the finished code before the images with this feature go to int. The reviews by the owners stay due before other people get access |
| B | No. The owners review the plan before the code starts |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [Assumptions](spec.md#assumptions). Source: [constitution, principle X](../../.specify/memory/constitution.md).
Scope, premises and consequences: Reviews by the owners of security and privacy; the reviews of the pull request stay as they are. One person uses int, with made-up data. Merging deploys nothing, because the images of int are pinned. With A, you arrange the review and record it in #267, and the approval of the plan names the deferral. With B, the code waits for the owners.

## Blocked

None.

## Settled

None.

These points follow from the issue, the code or earlier decisions and aren't questions. Say so if one is
wrong: **Run all callers** makes no voice calls (#513), so it never offers the choice; deleting always
covers all recordings of a call or run; and expired, deleted and never stored recordings share one
sentence, because the server deliberately doesn't tell them apart. They are in the
[assumptions](spec.md#assumptions), FR-005 and FR-008.
