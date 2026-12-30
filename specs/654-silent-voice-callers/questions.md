---
feature: 654-silent-voice-callers
gate: clarify
round: 1
status: answered
presentation_id: P654-C1
---

# Open questions: clarify round 1

The agent paused because these decisions need a person. Answer them on the pull
request in one comment that starts with `@copilot`, for example:

`@copilot P654-C1 Q1: A, Q2: yes, Q3: B, Q4: yes`

`yes` accepts the recommendation. Questions that you leave out stay open. In a live
agent session, answer in the chat.

### Presentation

```json
{"gate": "clarify", "revision": "commit:2e0e5fdce8deb589dbe25e479a297ed767ad9a7e", "presentation_id": "P654-C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4"], "prior_ids": []}
```

## Ready

## Q1: How the words are given

**Question:** May the second attempt give the caller's words to its voice without the marks around them? (FR-002, FR-003)

Why it matters: The marks (`<say>` and `</say>`) keep the words apart from orders, and you decided in #581 that they stay. The issue proposes to leave them out in the second attempt, because that form worked on 30 December.

**Recommended:** Option A: the plain form is the only one known to work, and it is used only when the voice was silent. The first attempt keeps the marks.

| Option | Description |
| --- | --- |
| A | Yes. The first attempt asks the voice to say the words between the marks, as the issue suggests. The second asks it to say the plain words. Marks inside the words are removed in both. The voice might then answer or change the words of a second attempt. |
| B | No. Both attempts ask the voice to say the words between the marks. This is stricter, but the second attempt can fail for the same reason as the first. |
| C | Use the plain words in both attempts, as on 30 December. This gives up the protection from #581 in every turn. |

Depends on: none. Covers: [FR-002, FR-003](https://github.com/PerfectThymeTech/allegro/blob/2e0e5fdce8deb589dbe25e479a297ed767ad9a7e/specs/654-silent-voice-callers/spec.md#functional-requirements).
Scope: How the words of a turn reach the caller's voice. Premises: The words can be influenced by what the service said; The caller's side has no tools and no agents. Consequences: Decides how well the words are protected and how likely the second attempt is to be heard.

## Q2: Twice in a row

**Question:** When does a caller count as silent twice in a row, so that the call fails? (FR-006)

Why it matters: It decides how soon a call is given up, and whether one bad turn is enough.

**Recommended:** Option A: one bad turn then doesn't cost the whole call, and the failure usually still comes before Allegro says goodbye.

| Option | Description |
| --- | --- |
| A | After two turns in a row in which both attempts had no sound. Dropped turns don't count and don't restart the count. The caller decides again about 15 seconds after the first silent turn, so the call fails about 25 to 45 seconds after the silence begins. |
| B | After the two attempts of one turn. The call fails about 10 seconds after the silence begins, but one bad turn is enough. |

Depends on: none. Covers: [FR-006](https://github.com/PerfectThymeTech/allegro/blob/2e0e5fdce8deb589dbe25e479a297ed767ad9a7e/specs/654-silent-voice-callers/spec.md#functional-requirements).
Scope: When a silent caller ends the call. Premises: A caller decides again after 15 seconds of silence; Allegro says goodbye after about 60 seconds of silence. Consequences: Decides when a call fails and how many calls are lost to a single bad turn.

## Q3: Silent goodbye

**Question:** What happens when the caller has decided to end the call, but its goodbye has no sound? (FR-003, FR-006)

Why it matters: Today the call ends as decided if the goodbye hasn't started after 5 seconds, which leaves almost no time for a second attempt.

**Recommended:** Option A: the caller's decision is right even if nobody hears the goodbye, and the second attempt gets a fair chance.

| Option | Description |
| --- | --- |
| A | The call waits up to about 10 seconds, so that the second attempt can be heard, and then ends as the caller decided (goal reached or gave up). If the turn before was silent too, it fails as in Q2. |
| B | Keep the 5 seconds and give a goodbye no second attempt. The call ends as the caller decided. |
| C | A goodbye that stays silent after both attempts always ends the call as failed. |

Depends on: none. Covers: [FR-003, FR-006](https://github.com/PerfectThymeTech/allegro/blob/2e0e5fdce8deb589dbe25e479a297ed767ad9a7e/specs/654-silent-voice-callers/spec.md#functional-requirements).
Scope: The ending of a call whose goodbye stays silent. Premises: A goodbye that has not begun after 5 seconds ends the call today. Consequences: Decides the result of calls whose goodbye stays silent.

## Q4: What the page says

**Question:** What should the page say about a call that failed because its caller stayed silent? (FR-006)

Why it matters: Today every failed call shows "Error" and "It ended with an error. Nothing is repeated by itself.", so nobody could see there that the caller was the cause.

**Recommended:** Option A: people see at once that Allegro isn't the cause, and calls are still counted as errors, not as passed or failed.

| Option | Description |
| --- | --- |
| A | "Error" as today, with a sentence of its own: "The simulated caller's voice stayed silent. This isn't a fault of Allegro." |
| B | The same text as for every error. The reason is only stored with the call. |
| C | A label of its own, "Caller silent", instead of "Error", with the sentence of A. It is still counted as an error. |

Depends on: none. Covers: [FR-006](https://github.com/PerfectThymeTech/allegro/blob/2e0e5fdce8deb589dbe25e479a297ed767ad9a7e/specs/654-silent-voice-callers/spec.md#functional-requirements).
Scope: The text for a call that failed because of a silent caller. Premises: All failed calls show the same text today. Consequences: Decides whether people see the cause on the page.

## Blocked

None.

## Settled

All four: Q1: A, Q2: A, Q3: A, Q4: A, answered by @marvinbuss in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/656#issuecomment-8238414108)
on 2026-12-30. The answers are in the spec under Clarifications.
