# Research: After the greeting, the voice waits for the caller

Sources: the issue with its corrected facts, the
[answers to round 1](https://github.com/PerfectThymeTech/allegro/pull/699#issuecomment-8285300485),
the [prompting guide](https://developers.openai.com/api/docs/guides/live-prompting), and the
code at `c14d5b0`. The design was tried in a copy outside the repository.

## When the voice goes on by itself

**Finding**: 3 known cases with GPT-Live 1.1: 2 in 40 calls of Quality run 27, and 1 in 14
calls in which the caller stayed silent. All began directly at the end of the greeting. None
came after a longer silence or an answer.

**What it means**: The voice doesn't know that its turn is over. So the request to listen
belongs to the greeting itself. This is a likely cause, not a proven one.

## How the voice gets the greeting

**Decision**: `session.commentary.append` stays, with the guide's words to read exactly, and
then to stop and listen (Q1, option A).

**Rationale**: The simulated callers' voice gets its words in this way since issue 654, with
the same model, and added nothing in the 40 calls.

**Alternatives considered**:

- `session.instructions.append`, as the guide says for a greeting: with it, the simulated
  callers stayed silent in 8 of 10 calls. A silent greeting is worse than this fault.
- That event first and the request to speak after about 4 seconds: a greeting that needs the
  second one likely misses the limit of 5 seconds.
- Only the rule in the voice text: versions that store an earlier text don't get it. A
  maintainer is testing whether it's enough with the new text.

**Known limit**: The guide says that a request to speak can be paraphrased, so the check in
`int` compares the words.

## A greeting in several parts

**Decision**: Each part has the words to read exactly. Only the last part asks to stop and
listen.

**Rationale**: Each message is limited to 500 bytes. With the words around it, 368 bytes are
left for the greeting in every part. A usual greeting fits into one part. The longest one in
the tests needs 4 parts instead of 3. A request to stop after an earlier part could cut the
greeting short.

**Alternative considered**: the request to listen as a message of its own. The voice could
say it aloud, and there would be a gap in which it can go on.

## The rule for silence

**Decision**: One line of the interruption policy names a greeting, a question and an answer.
It gives the caller the next turn, says that silence means thinking, and lists what not to do.

**Rationale**: These are the guide's points in fewer words. The guide's own paragraph is about
250 bytes longer than today's line, and issue 674 asks that the text doesn't grow.

**Alternatives considered**:

- The guide's paragraph word for word: the text would grow, or other rules would have to go.
- A fixed line that the runtime adds to every voice text: it would change own texts (Q2,
  option C).
- The rule only for GPT-Live 1.1 and 1.2: the issue wants the same texts for all models.

## Shorter words elsewhere in the text

**Decision**: Five other lines lose words, not rules.

**Rationale**: The new line needs about 100 bytes more. Nothing that a test or an earlier
issue fixed is dropped.

## Earlier shipped texts

**Decision**: The list of known texts gets one more entry. Stored texts stay (Q2, option A).

**Rationale**: This is how every earlier change worked. The words for handing over work are
still replaced for all known texts.

## What reacts to the change

In the copy, only the expected tests failed: the three tests of the greeting's words in
`test_voice_endpoint.py`, one in `test_live_composition.py`, and the test that holds the
rules for listening in the console. In the browser journey, the stand-in for the voice
expects an event ID with marked words, and the greeting has none.
