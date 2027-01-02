---
feature: 733-pronunciation-style
gate: clarify
round: 1
status: answered
presentation_id: P733C1
---

# Clarify round 1 (answered)

Presentation ID: **P733C1**. The [spec](https://github.com/PerfectThymeTech/allegro/blob/c7e4b0116e5c53b1b4807b7777e7b0e1eb9436ef/specs/733-pronunciation-style/spec.md) is written. These two decisions are
yours. Answer with one comment on the pull request, for example:

- `@copilot P733C1 Q1: A, Q2: A`
- `yes` or `recommended` instead of a letter takes the recommendation. Short answers of up to
  five words also work.

You can answer one or both. The other stays open.

## Ready

## Q1: Change of language

**Question:** Which entries does the voice use when a caller changes the language during a call? (FR-003)

Why it matters: An English call in which the caller goes on in German uses no entry that is only for German.

**Recommended:** Option A: It is what your issue says, and it is exact and easy to test. A name that must always be right gets an entry without a language.

| Option | Description |
| --- | --- |
| A | Those of the language in which the call starts, and those without a language, for the whole call. |
| B | All entries are sent, each with its language, and the voice picks those that fit what it is speaking. This changes the criterion that only entries for this language are used. |

Depends on: none. Covers: [FR-003](https://github.com/PerfectThymeTech/allegro/blob/c7e4b0116e5c53b1b4807b7777e7b0e1eb9436ef/specs/733-pronunciation-style/spec.md#functional-requirements).

Scope: Voice calls in which the caller changes the language.

Premises:

- The language of a call is set at its start and nothing detects a change.
- The instructions of the voice are fixed when the call starts.

Consequences: A misses entries for a language that the caller changes to. B sends all entries in every call, which the issue rules out, and the model has to choose.

## Q2: Number of entries

**Question:** How many entries may the list have at most? (FR-011, FR-012)

Why it matters: The list shares a fixed room of 16 KB with the other instructions of the voice, and the page must say how many more fit.

**Recommended:** Option A: The number on the page stays easy to understand, 50 entries of full length in Latin letters fit next to today's text, and a shorter list is easier for the voice to follow.

| Option | Description |
| --- | --- |
| A | 50. The page says, for example, "12 of 50 words". If a long voice text of your own leaves less room, the page shows the smaller number. |
| B | No fixed number: as many as fit, often more than 100 short names. The number that still fits then changes with the length of each word. |
| Short | Another highest number |

Depends on: none. Covers: [FR-011, FR-012](https://github.com/PerfectThymeTech/allegro/blob/c7e4b0116e5c53b1b4807b7777e7b0e1eb9436ef/specs/733-pronunciation-style/spec.md#functional-requirements).

Scope: Limit of the pronunciation list of one version.

Premises:

- Allegro sends at most 16 KB of instructions to the voice, and today's text needs about 3.5 KB of it.
- The list of what the agents can do keeps its room of up to 4 KB.
- An entry has up to 40 and 60 characters.

Consequences: Both keep every other instruction whole. With a very long voice text of your own, fewer entries fit, down to none. Japanese and Hindi letters need three times the room, so fewer of those entries fit too.

## Worth knowing

These follow from the issue or from how Allegro works today. Say so if one is wrong:

- **Examples for the style**: "Warm and calm, in short sentences.", "Friendly and lively, like a
  helpful colleague." and "Formal and precise, without small talk."
- **Length**: a word has up to 40 characters, and how it is said up to 60.
- **Order**: #723 isn't in `main` yet. The contract work of this feature starts after it is merged.
- **Recordings in `int`**: the calls before the change can be recorded now. Those after it need the
  deployment, so they follow the merge.

## Blocked

None.

## Settled

Both answered by @marvinbuss on 2027-01-02 in [this comment](https://github.com/PerfectThymeTech/allegro/pull/750#issuecomment-8305593447), to the spec at `c7e4b011`:

- Q1: A, the entries of the language in which the call starts and those without a language, for the whole call. Covers FR-003.
- Q2: A, 50 entries, and the smaller number if less room is left. Covers FR-011 and FR-012.

Everything under *Worth knowing* is confirmed there too.

## Presentation record

```json
{
  "gate": "clarify",
  "revision": "commit:c7e4b0116e5c53b1b4807b7777e7b0e1eb9436ef",
  "presentation_id": "P733C1",
  "ready_ids": [
    "Q1",
    "Q2"
  ],
  "prior_ids": []
}
```
