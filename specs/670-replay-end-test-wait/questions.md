---
feature: 670-replay-end-test-wait
gate: clarify
round: 1
status: answered
presentation_id: P670-1
---

# Open questions: clarify round 1

**Answered** by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/671#issuecomment-8248065283): Q1: B. If the time of the
session gets short, 10 runs are enough for the keyboard test too.

The cause in the issue is confirmed: with the confirmation held back, the keyboard test failed
in all three variants, on the focus check that failed in CI. No test checks the focus after
going back early yet, so the second case is new. The
[spec](https://github.com/PerfectThymeTech/allegro/blob/b90e6017c6ba49c16288168509496976141e45a7/specs/670-replay-end-test-wait/spec.md)
has the details.

## Ready

## Q1: The voice test with the same fault

**Question:** Should this change also fix `test_a_voice_session_on_a_draft_is_replayed_as_the_understood_words`, which has the same fault, and how often must it pass in a row with all CPUs busy? (FR-001, SC-002)

Why it matters: this test can also throw a pull request out of the merge queue, but the issue names only the keyboard test.

**Recommended:** Option A: the test is in the same file, failed in the same trial for the same reason, and needs only a few lines.

| Option | Description |
| --- | --- |
| A | Fix it too, and run it 20 times in a row like the keyboard test. The proof then takes about 45 minutes instead of 25. |
| B | Fix it too, but run it only three times in a row, as in #601. The keyboard test still runs 20 times. |
| C | Leave it as it is. It gets an issue of its own. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-001 and SC-002](https://github.com/PerfectThymeTech/allegro/blob/b90e6017c6ba49c16288168509496976141e45a7/specs/670-replay-end-test-wait/spec.md#requirements-mandatory).
Scope, premises and consequences: only browser tests of the comparison. The page doesn't change
with any option. The times are estimated from one run with all 4 CPUs busy.

## Blocked

None.

## Settled

- Q1: B, fix the voice test too and run it three times in a row. By [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/671#issuecomment-8248065283), for the spec at `b90e6017`.

## Presentation record

```json
{"gate": "clarify", "revision": "commit:b90e6017c6ba49c16288168509496976141e45a7", "presentation_id": "P670-1", "ready_ids": ["Q1"], "prior_ids": []}
```
