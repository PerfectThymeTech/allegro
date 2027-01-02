# Research: An honest answer at once, and numbers that are said twice

Sources: the issue, the
[answers to round 1](https://github.com/PerfectThymeTech/allegro/pull/707#issuecomment-8292589116),
the specs of issues 604 and 674, and the code at `b02a2d0`. The wording was tried in a copy
outside the repository. No real model is available there, so the tests show what the agents are
told, not what a model does with it.

## Why the question was skipped

**Finding**: In a call, every agent is told: "If it already answered whether the caller talks to
a person, answer only the rest." Nothing says what to do if the voice didn't answer, or what
counts as an answer. The fixed line asks for the honest sentence, but it comes much earlier and
begins with "Don't mention it yourself".

**What it means**: This is a likely cause, not a proven one. Before feature 674 added the note,
only the fixed line was there. The three earlier rounds had the answer, so the fault doesn't
come every time.

**Decision**: The note says first what to do, and then the only exception. The fixed line says
"in the same answer" and "even if the greeting said so".

**Alternatives considered**:

- Put the exception at the end, after "answer the rest": it could be read as leaving out the rest
  too when the voice was faster (Q3).
- Drop the sentence from the note: the caller would hear the answer twice when the voice was
  faster, which issue 674 fixed.
- Let the application recognize the question and check the answer: it would need a list of
  phrases in every language. The issue asks for clearer words.
- List what doesn't count, such as "I'll check that": "unless the voice already said so" covers
  it with fewer words.

## Where the rule for numbers goes

**Decision**: At the end of the note `ALREADY_SAID` (Q1, option A).

**Rationale**: The application adds the note itself, only in calls, for every agent that works on
a request. It doesn't count toward the size limit, and editors can't remove it.

**Alternatives considered**:

- `VOICE_PLATFORM_RULES`: published versions store these rules, so they would keep the fault
  (Q1, option B).
- A second fixed line after the platform rules: both applications, the preview in the Studio and
  the size limits would have to know it.
- A constant of its own for the same place: the same words for the agent, but more code and more
  changed tests.

## How short it can be

**Decision**: Two sentences with one English example.

**Rationale**: Every word goes along with every request. The rule itself names no language, and
the example shows what goes wrong today.

**Alternatives considered**:

- Also the German example "fünfzig, fünf null": 5 to 10 more words for the same rule. If calls in
  German show the fault after the deployment, it can be added.
- Leave out the case that doesn't match: the answer to Q2 asks for it.

## What reacts to the change

In the copy, both planned regressions failed with the old words and passed with the new ones, for
default and for own texts. The tests of step 2 in the [quickstart](quickstart.md) passed there
without a change, because they compare with the constants. That is why the regressions check the
words themselves. The full suite runs in Project checks.
