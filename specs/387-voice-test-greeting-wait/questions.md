---
feature: 387-voice-test-greeting-wait
gate: clarify
round: 1
status: open
presentation_id: P387-C1
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. Add one comment to the
pull request that starts with `@copilot` and names the presentation ID
`P387-C1`, for example:

`@copilot P387-C1 Q1: A, Q2: A`

`yes` accepts a recommendation.

```json
{"presentation": {"gate": "clarify", "revision": "afc0aa5", "presentation_id": "P387-C1", "ready_ids": ["Q1", "Q2"], "prior_ids": []}}
```

## Ready

## Q1: Which tests to correct

**Question:** Should the fix also cover two more tests in the same file that have the same fault?

Why it matters: they can turn the required check red for the same wrong reason.

The issue names two tests. In a trial, each held greeting request took 0.5
seconds longer after its release. Both named tests then failed in every variant
with `'pending' == 'complete'`, and so did these two (25 of 25 runs in total).
The trial change is reverted.

- `test_a_greeting_without_text_by_the_deadline_is_cancelled_and_never_spoken`
  waits a fixed 0.2 seconds.
- `test_live_gets_voice_instructions_with_the_static_block_when_updates_are_off`
  waits a fixed 0.1 seconds.

**Recommended:** Option A: it is the same fault and the same wait, in the same file, and it saves a second issue.

| Option | Description |
| --- | --- |
| A | Correct all four tests with the same wait |
| B | Correct only the two tests that the issue names |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-001](spec.md#functional-requirements), [FR-002](spec.md#functional-requirements).
Scope, premises and consequences: test code only, all assertions stay. With B,
the other two tests keep their fixed waits and can still fail at random.

## Q2: Keep the delay

**Question:** Should the small delay that proves the fix stay in the corrected tests?

Why it matters: it decides whether a missing wait shows up at once or only now and then.

**Recommended:** Option A: if someone removes the wait later, the test then fails every time instead of now and then.

| Option | Description |
| --- | --- |
| A | Keep a small delay in the corrected tests only |
| B | Use the delay once as proof and record the result, but don't keep it |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [SC-001](spec.md#measurable-outcomes).
Scope, premises and consequences: the delay slows the held request, and the test
still waits for the request to finish, not for a fixed time. With A, each run of
a corrected test takes a fraction of a second longer. Other tests that use the
same fixture don't change.

## Blocked

None.

## Settled

None.
