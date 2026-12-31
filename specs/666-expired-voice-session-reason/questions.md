---
feature: 666-expired-voice-session-reason
gate: analyze
round: 2
status: answered
presentation_id: P666-2
---

# Open questions: analyze round 2

Presentation ID: **P666-2**. Answer in one comment on the pull request, for example
`@copilot P666-2 Q5: A`. `Q5: yes` accepts the recommendation. This answer doesn't approve the
implementation; that is a separate question after the next clean check.

## Analysis scan

```json
{"revision": "commit:c26bfd0d837e639c04330fb13abb441591f52554", "pass": 2, "finding_ids": ["F3"]}
```

## Answered

**Q5: A**, by @marvinbuss in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/667#issuecomment-8244648361).

## Q5: A call that is still running when the session expires

**Question:** How should we resolve a call to a customer system that is still running when the voice session expires, which the current plan would still close with 4502 instead of 4401? (F3, HIGH)

Why it matters: the session ended because it expired, so FR-001 asks for 4401 `session_expired`.
Such a call may only run until the session ends. It therefore stops with a timeout, and the plan
only looks for an expiry. On a copy of the runtime the Test page closed with 4502
`model_unavailable` in 4 of 4 runs, both today and with the plan.

**Recommended:** Option A: it covers this case and is smaller than the plan. It needs no state or setting, and it keeps your answer to Q2, because the check looks at the ended mark before the time.

| Option | Description |
| --- | --- |
| A | When failed work ends a voice session, check right there whether the session has expired, and if so pass `session_expired` on. This replaces steps 2 and 3 of the plan: one small method in `services/admission.py`, and no change to `capability_client.py`. T003 gets a test for this case. |
| B | Keep the plan and exclude this case from FR-001. It keeps closing with 4502, as today. |
| Short | Your own resolution (10 words or fewer) |

Depends on: none. Covers: F3, HIGH,
[plan, steps 2 and 3](https://github.com/PerfectThymeTech/allegro/blob/c26bfd0d837e639c04330fb13abb441591f52554/specs/666-expired-voice-session-reason/plan.md#design);
[FR-001](https://github.com/PerfectThymeTech/allegro/blob/c26bfd0d837e639c04330fb13abb441591f52554/specs/666-expired-voice-session-reason/spec.md#requirements).
Scope, premises and consequences: only the work on a request on the Test page. On the copy, option
A gave 4401 in 4 of 4 runs. A call that failed before the expiry and a lost authority closed as
they do today, also in 4 of 4 runs each. The trial put the timeout into the work directly; that the
real client reports a timeout was tried separately.

## Blocked

None.

## Settled

- **Q1: A** and **Q2: A**, answered by @marvinbuss in
  [one comment](https://github.com/PerfectThymeTech/allegro/pull/667#issuecomment-8243939668).
  The [first list](https://github.com/PerfectThymeTech/allegro/blob/c26bfd0d837e639c04330fb13abb441591f52554/specs/666-expired-voice-session-reason/questions.md)
  shows the options.

I settled two smaller findings myself. The approval question will list them again:

- **Q3** (F1, MEDIUM): the test for words also checks the reason that the voice relay passes on,
  because the close code alone is sometimes right by chance before the fix.
- **Q4** (F2, LOW): the work passes the expiry on after its failure diagnostic, so that diagnostic
  is still recorded.

## Presentation record

```json
{"gate": "analyze", "revision": "commit:c26bfd0d837e639c04330fb13abb441591f52554", "presentation_id": "P666-2", "ready_ids": ["Q5"], "prior_ids": ["P666-1"]}
```
