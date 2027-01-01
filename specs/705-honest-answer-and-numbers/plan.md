# Implementation Plan: An honest answer at once, and numbers that are said twice

**Branch**: `copilot/fix-agents-skip-questions` | **Date**: 2027-01-01 | **Spec**: [#705](spec.md)

## Summary

Only words change, in two fixed texts that the application adds itself. So they reach every
workflow as soon as the change is deployed, also published versions and own texts:

1. **The honest answer.** The fixed line about being an AI and the note for agents in a call say
   clearly when the question counts as answered.
2. **Numbers.** The same note gets two short sentences about a number that is said twice or
   corrected.

Each part has its own failing test and its own commit.

Rationale: The agents followed a note that is easy to misread: it talks about a question that the voice "already answered", but not about what to do if it didn't. The note is the last thing an agent reads before it answers, it exists only in calls, and it doesn't count toward the size limit of a published version, so it is the right place for the rule about numbers too.

Checks: The two regressions in quickstart.md fail before their fix and pass after it, for default and own texts. The tests for size limits, text conversations and equal copies keep their results, and the repository check and Project checks pass.

Evidence: {"track":"standard","reason":"intentChanged","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 in `code/backend` (FastAPI) and `code/management` (Reflex), on Azure Container Apps,
as today; pytest and the linters of `ci.py check`. No new dependency, setting, message, stored
field or service.

## Design

**Part 1: the honest answer (FR-001 to FR-003).** Two texts change.

The fixed line `AGENT_RULE`, for every agent in calls and in text conversations. It is in
`domain/ai_introduction.py` of the runtime and, byte for byte the same, in
`services/ai_introduction.py` of the console:

```diff
-Then say honestly in one sentence that you are an AI, and go on with their request.
+Then say honestly in the same answer, in one sentence, that you are an AI, even if the greeting said so, and go on with their request.
```

The note `ALREADY_SAID` in `domain/configuration.py` of the runtime, for every agent in a call
except the goodbye:

```diff
-If it already answered whether the caller talks to a person, answer only the rest.
+If the caller asks whether they talk to a person, say once that you are an AI, unless the voice already said so in reply (a greeting doesn't count), and answer the rest.
```

- "Said so" means "said that it is an AI". "Sure, I'll check that." doesn't say so, and a
  greeting isn't a reply. So neither counts as the answer.
- The exception stands directly after the honest answer, and the rest at the end: the rest of the
  request is answered in every case.
- "Once" covers a call without a greeting whose first question is this one. There, the agent is
  also asked to introduce itself as an AI, and the caller should hear it only once.

**Part 2: numbers (FR-004, FR-005, FR-009).** The same note gets these two sentences at its end:

```text
A number said in full and then digit by digit is one number: "fifty, five zero" is 50, not 550. If the two don't match, first ask once which is meant; after a correction, only the corrected number counts.
```

- "In full" also covers a transcript that writes "50, five zero".
- "First ask" means that nothing is looked up before the caller has answered.
- Other numbers aren't touched: two different numbers and a number that is read in groups stay as
  they were said.

**What the words cost.** The instruction on the pull request asks for a short line, because it
goes along with every request. The rule for numbers has 2 sentences and 204 bytes. Part 1 adds
88 bytes to the note and 51 bytes to the fixed line. Together that is about 65 words more for
each step of an agent in a call, and about 10 in a text conversation.

**What stays.** The voice's own rules, the request for an introduction, the other notes, all
default texts that editors see, and every stored text stay as they are. The size limit already
leaves out both texts, so published versions at the limit still work (FR-007). Text
conversations never get the note (FR-006). The name `ALREADY_SAID` stays; its comment says that
the note now also covers numbers.

**Documents (FR-008).** In the commits of the parts:

- Part 1: "When somebody asks" in `docs/conversation-endpoints.md` and "Honest answers" in
  `docs/configuration-guide.md`.
- Part 2: "Numbers" and "While a request runs" in `docs/configuration-guide.md`.

Rejected alternatives are in the [research](research.md).

## Constitution Check

Checked before and after the design; no violations.

- **II**: no new data, tool or permission. Lookups keep their checks on the server.
- **III**: the documents change in the same commits.
- **IV, VI**: no new service, request or wait. Each agent step reads about 65 more words.
- **IX**: each part begins with a test that is seen to fail.
- **X**: Standard track, because no approved requirement covers numbers yet.
- **XI, XIII, XIV**: a person approves before any code. Separate agents review the change, and a
  person merges it.
- **XVI**: no new function or constant; two existing texts change.
- **XVIII**: the instructions of the agents change, so the six calls of SC-004 in `int` are the
  recorded check. Nothing is due before the approval or the merge. The result is due before a
  release beyond `int`, and a maintainer records it in the issue.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/domain/ai_introduction.py        # part 1: the fixed line
code/management/management_app/services/ai_introduction.py       # part 1: the same line
code/backend/src/caller_runtime/domain/configuration.py          # parts 1 and 2: the note
code/backend/tests/contract/test_voice_endpoint.py               # both regressions
code/backend/tests/unit/test_conversation.py                     # part 2: not in text
docs/conversation-endpoints.md                                   # part 1
docs/configuration-guide.md                                      # parts 1 and 2
```
