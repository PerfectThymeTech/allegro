---
feature: 160-session-to-caller
gate: clarify
round: 1
status: answered
presentation_id: P160-1
---

# Open questions: clarify round 1

Both are answered: Q1: A, Q2: A, in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/474#issuecomment-8136920823)
from @marvinbuss's account. Copilot decided them under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685).
They are recorded in the [spec](spec.md#clarifications).

```json
{"presentation": {"gate": "clarify", "revision": "commit:2caa226a28e6cd8a15bd2d9d8d52c8525a275b4f", "presentation_id": "P160-1", "ready_ids": ["Q1", "Q2"], "prior_ids": []}}
```

## Ready

## Q1: Opening the form during a running test

**Question:** When the caller is written, should the form open by itself although that ends a test that is still running? (FR-011)

Why it matters: the form is on another page, and leaving Test Lab ends a running test and removes its conversation from the page.

**Recommended:** Option A: it matches the first acceptance criterion and needs no extra step. After an error the test goes on, as the issue asks.

| Option | Description |
| --- | --- |
| A | The form opens by itself. While the caller is being written, Test Lab says that opening the form ends the test. |
| B | Test Lab shows **Open form** when the caller is written. The test goes on until the editor chooses it. |
| C | The button is off until the test has ended. |

Depends on: none. Covers: [FR-011](spec.md#functional-requirements).
Scope, premises and consequences: Console v2 only. Leaving Test Lab ends a running test today. The answer decides the last step in Test Lab and the browser journey.

## Q2: How the conversation reaches the server

**Question:** May the open page send the conversation to the server when the editor chooses the button, as Judge this turn does? (FR-012)

Why it matters: the issue takes the conversation "from the test page on the server", but the server has no copy of it. Only the browser does.

**Recommended:** Option A: it works like Judge this turn (#372) and adds no new copy of a conversation. An editor could change the text that they send, but that only affects their own form.

| Option | Description |
| --- | --- |
| A | The page sends it with the click. The server checks that the session is the editor's own, passes the text on and doesn't keep it. |
| B | The server keeps its own copy of every test's conversation while the test runs, and uses that. |

Depends on: none. Covers: [FR-012](spec.md#functional-requirements).
Scope, premises and consequences: Console v2 only. Only the browser has the conversation today. The answer decides what the server receives and keeps, and what the privacy review covers.

## Blocked

None.

## Settled

None.
