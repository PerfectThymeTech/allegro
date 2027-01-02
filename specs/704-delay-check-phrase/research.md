# Research: The voice no longer announces a check before its answers

## Why not the setting

The setting `acknowledgement_delay_ms` was dropped, because Azure refused it in November with
`unknown_parameter` ([specs/006, R3](../006-modality-aware-agents/research.md)) and a stricter
voice text is enough.

## What was measured

Three rounds in `int` with GPT-Live 1.1, 20 recorded calls each, with the numbers from
[issue 704](https://github.com/PerfectThymeTech/allegro/issues/704):

| | R18, shipped text | R19, stricter | R20, stricter and varied |
| --- | --- | --- | --- |
| Answers that announce a check | about 39 of 50 | 2 of 48 | **0 of 58** |
| Without a handover: half / 90 % within | 4.0 / 5.3 s | 2.8 / 3.5 s | **2.45 / 3.6 s** |
| With a handover: half / 90 % within | 4.2 / 5.9 s | 4.1 / 6.0 s | **4.2 / 5.5 s** |
| Callers that reached their goal | 20 of 20 | 19 of 20 (#709) | **20 of 20** |
| Most frequent reaction | | "Sure.", nearly half | "Of course.", about a quarter |

## Decisions

- **The text of R20.** With the text of R19, nearly half of the reactions were "Sure.", and 2 of
  48 answers still announced a check.
- **A fixed limit of 2,400 bytes.** "Not longer than before" would forbid this text, and without
  any limit the text would grow with each change.

## Trial of the change

In a copy outside the repository, both text files, the hash, the fixture, the limit and the test
of the wording were changed as planned. 271 backend tests that use the voice text or start voice
calls and 85 management tests passed. The new test of the wording failed with the present text.
Only files that the plan names had to change.
