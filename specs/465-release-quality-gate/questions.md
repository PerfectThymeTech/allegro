---
feature: 465-release-quality-gate
gate: clarify
round: 1
status: answered
presentation_id: P465-C1
---

# Open questions: clarify round 1

Two decisions need a person. Answer in one pull request comment that starts with `@copilot`, for example:

`@copilot P465-C1 Q1: A, Q2: yes`

`Q2: yes` or `Q2: recommended` accepts the recommendation. You can also write a different answer of at most five words. Questions you leave out stay open. In a live agent session, answer in chat.

Presentation **P465-C1**, for the spec at [`8fbbc60`](https://github.com/PerfectThymeTech/allegro/blob/8fbbc6093cf91b66839c9db9d81a90185516bff0/specs/465-release-quality-gate/spec.md):

```json
{"gate": "clarify", "revision": "commit:8fbbc6093cf91b66839c9db9d81a90185516bff0", "presentation_id": "P465-C1", "ready_ids": ["Q1", "Q2"], "prior_ids": []}
```

## Ready

## Q1: Publishing without a draft

**Question:** Where the gate is required, does the server also refuse a publish that doesn't come from a draft? (FR-010)

Why it matters: The older editing pages and the command for the default prompts publish without a draft. Such content can't be tested before it is live, so it never has a result. If these ways stay open, anyone who may publish can go around the gate.

**Recommended:** Option A: it is the rule that #355 already uses for the approval of a second person, and it leaves no way around the gate. The downside: the gate can't be required in the live app until it has drafts.

| Option | Description |
| --- | --- |
| A | Yes, every one except the first configuration of a new environment. The console doesn't start if the gate is required while drafts are off |
| B | No. Only publishing a draft is checked; the older pages and the command publish without a result |
| C | Yes, but the default prompts command may still publish without a result |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [FR-010](spec.md#functional-requirements).
Scope, premises and consequences: Only environments that require the gate; none does with this change. Only a draft or the live version can be run. With A and C, going back to earlier content in an emergency needs a draft and a passed run first.

## Q2: A run that stops on its own

**Question:** Does the editor get a notification when their run stops before its end without anyone cancelling it? (FR-013)

Why it matters: A run stops, for example, when another version goes live during a run on the live version, or after 24 hours. It has no result then. The issue only names a finished run, so the editor could wait for a message that never comes.

**Recommended:** Option A: the editor waits for this run and has to start it again. It needs only a second wording of the same notification.

| Option | Description |
| --- | --- |
| A | Yes: "Quality run stopped", with the reason and without a result |
| B | No. Only a finished run sends one; the Quality page shows the stop |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [FR-013](spec.md#functional-requirements).
Scope, premises and consequences: Quality runs only. A run that someone cancels sends no notification in either case.

## Blocked

None.

## Settled

None.
