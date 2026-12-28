---
feature: 513-voice-caller-runs
gate: clarify
round: 1
status: answered
presentation_id: P513-1
---

# Open questions: clarify round 1

Two decisions need a person before planning starts. Answer both in one pull request comment, for example
`@copilot P513-1 Q1: A, Q2: A`. `yes` accepts a recommendation. An answer you leave out stays open.

They are about the [specification at f5c587c](https://github.com/PerfectThymeTech/allegro/blob/f5c587c63eaebdb2a32e56526ffb451353072138/specs/513-voice-caller-runs/spec.md).

```json
{"presentation": {"gate": "clarify", "revision": "commit:f5c587c63eaebdb2a32e56526ffb451353072138", "presentation_id": "P513-1", "ready_ids": ["Q1", "Q2"], "prior_ids": []}}
```

## Ready

## Q1: Run all callers

**Question:** Should "Run all callers" on the Simulated callers page also make calls, or only a run on the Quality page? (FR-001)

Why it matters: That page repeats each caller up to 10 times. Because calls run one after another, a single voice caller could then keep a run busy for up to 100 minutes.

**Recommended:** Option A: the issue describes only the Quality page, and only its runs count for the release gate. "Try one call" stays the way to call from the other page.

| Option | Description |
| --- | --- |
| A | Only the Quality page. **Run all callers** still leaves voice callers out and says so |
| B | Both pages, with one call for each voice caller, whatever number is chosen for text |
| C | Both pages, with 1 to 10 calls for each voice caller, as for text |

Depends on: none. Covers: [FR-001](spec.md#functional-requirements).
Scope, premises and consequences: both pages leave voice callers out today. B and C also change the texts and the time shown on the Simulated callers page.

## Q2: Most calls in one run

**Question:** How many calls may one run make at most? (FR-004)

Why it matters: A call can take 10 minutes, and calls run one after another. Until they are done, other runs wait and **Try one call** is refused while a call is going on.

**Recommended:** Option A: that is at most 3 hours and 20 minutes of calls. Without a limit, 200 calls could take 33 hours, but the copy of a draft that a run tests expires after 24 hours.

| Option | Description |
| --- | --- |
| A | 20 calls. With more voice callers on, a run can't start, and the page says to switch some off |
| B | No limit of its own, only the 200 conversations of every run. Very long runs on a draft can fail |
| C | 6 calls, so at most 1 hour. With more, a run can't start, as in A |
| Short | Another number |

Depends on: none. Covers: [FR-004](spec.md#functional-requirements).
Scope, premises and consequences: in every option the question before the start says how many minutes the calls take at most, and **Cancel run** ends them.

## Blocked

None.

## Settled

- Q1: A, only the Quality page. Answered by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8167717297) for `P513-1`. Covers: [FR-001](spec.md#functional-requirements).
- Q2: A, 20 calls, and the page says how many voice callers to switch off. Answered by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8167717297) for `P513-1`. Covers: [FR-004](spec.md#functional-requirements).
