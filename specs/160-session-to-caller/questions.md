---
feature: 160-session-to-caller
gate: analyze
round: 4
status: answered
presentation_id: P160-2
---

# Open questions: analyze pass 4

One question is left before the approval. It comes separately because the problem came back after
the agent's own fix, and then a person has to decide. After the answer, the agent changes the plan,
checks everything once more and asks for the approval.

```json
{"presentation": {"gate": "analyze", "revision": "commit:0aceed7f3bde2d181c9f51e54706f0e82c18c9a5", "presentation_id": "P160-2", "ready_ids": ["Q17"], "prior_ids": ["P160-1"]}}
```

### Analysis scan

```json
{"revision": "commit:0aceed7f3bde2d181c9f51e54706f0e82c18c9a5", "pass": 4, "finding_ids": ["U1"]}
```

## Ready

## Q17: Who opens the form

**Question:** Who should open the form when the caller is written, so that it never opens after Test Lab has already shown the 30-second error? (U1, HIGH; reappeared after remediation)

Why it matters: today's plan lets the page confirm that it still waits, and then the server opens the form. If the connection is lost between the two, Test Lab shows the error after 30 seconds, but the form still opens later and ends the test that should go on.

**Recommended:** Option A: nothing can come between the check and the opening, and the extra confirmation goes away. The console's command palette already opens pages this way.

| Option | Description |
| --- | --- |
| A | The open page opens the form itself, in the same step in which it checks its clock and the click. The server only says that the caller is ready and keeps the text for the Simulated callers page. When the 30 seconds are over, the page shows the error, opens nothing and tells the server to remove the text. |
| B | Keep the design. The page stops its clock when it confirms, and Test Lab says that the form is opening. If the connection is lost at exactly that moment, the form can open later than 30 seconds after the click, without an error before it. |
| Short | Your own solution (10 words or fewer) |

Depends on: none. Covers: U1, [FR-008 and FR-011](spec.md#functional-requirements), [SC-001](spec.md#measurable-outcomes).
Scope, premises and consequences: Console v2 only. The answer decides the last step in Test Lab, how the text reaches the form, and the test with a delayed answer in T004. The [plan](https://github.com/PerfectThymeTech/allegro/blob/0aceed7f3bde2d181c9f51e54706f0e82c18c9a5/specs/160-session-to-caller/plan.md#decisions-left-to-the-plan) has the current design. The independent reviewer rates it HIGH; the agent rates it MEDIUM, because the moment is very short.

## Blocked

None.

## Settled

- Q1 and Q2 were [answered in clarify](https://github.com/PerfectThymeTech/allegro/pull/474#issuecomment-8136920823).
- Q3 to Q16 are agent decisions, listed with their reasons in the [ledger](gates.md). The approval
  question will name each one, so that you can overturn it.

## How to answer

Comment on the pull request, for example `@copilot P160-2 Q17: A`.
