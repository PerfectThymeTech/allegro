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

The remarks during a longer wait were measured in `int` on 2 January with a made-up slow answer. The
voice needs about 3 seconds to say one. If the answer took at least that much longer, the caller
heard the remark in 3 of 3 calls: once with the text of R20, twice with a longer form of the final
line. With less time left, no call had it, with either text.

## Decisions

- **The text of R20.** With the text of R19, nearly half of the reactions were "Sure.", and 2 of
  48 answers still announced a check.
- **"Until the application sends text".** In R20 the second line said "until the result comes". That
  seemed to forbid the remarks that the application sends during a longer wait. The clearer line
  also names fewer verbs, so the text has 2,393 bytes. This final form wasn't measured in a round
  with 20 callers; SC-003 does that after the deployment.
- **A fixed limit of 2,400 bytes.** "Not longer than before" would forbid this text, and without
  any limit the text would grow with each change.

## Trial of the change

Before the second line got its final wording, in a copy outside the repository, both text files, the hash, the fixture, the limit and the test
of the wording were changed as planned. 271 backend tests that use the voice text or start voice
calls and 85 management tests passed. The new test of the wording failed with the present text.
Only files that the plan names had to change.
