# Implementation Plan: After the greeting, the voice waits for the caller

**Branch**: `copilot/bug-fix-gpt-live-voice-issue` | **Date**: 2027-01-01 | **Spec**: [#698](spec.md)

## Summary

Two parts that don't depend on each other, each with its own failing test and its own commit:

1. **The greeting.** The runtime asks the voice to read the greeting exactly, and then to stop
   and listen. This works at once in every call.
2. **The rule for silence.** The shipped voice text names a greeting, a question and an answer,
   and says what not to do while the caller is quiet. This reaches a workflow when its default
   voice text is restored and published.

Rationale: All three known cases began directly at the end of the greeting, so the words that come with the greeting matter most. The rule in the shipped text covers the time after questions and answers too. Both use the words of the published guide and places that already exist.

Checks: The two regressions in quickstart.md fail before their fix and pass after it, the tests for waits, goodbyes, the long silence and shipped texts keep their results, and the repository check and Project checks pass.

Evidence: {"track":"standard","reason":"intentChanged","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and asyncio in `code/backend` (FastAPI) and `code/management` (Reflex), on Azure
Container Apps, as today; pytest and the linters of `ci.py check`. No new dependency,
setting, message, stored field or service.

## Design

**Part 1: the greeting (FR-002, FR-003).** `greet_once` in `api/voice.py` sends the greeting
with `session.commentary.append` in parts of at most 500 bytes, as today. Each part now has
words around it:

```text
Read the following exactly, without an introduction or explanation: <say> [part]</say>
```

After the last part, and only there, follows:

```text
 Then stop and listen: the caller has the next turn.
```

- A new function `greeting_parts` in `services/speech_parts.py` makes these parts. It uses
  `split_reply` with less room, so that each message stays within 500 bytes, and leaves out
  empty parts.
- The first line and the marks are the ones that the simulated callers' voice gets
  (`READ_START` and `READ_END` in `domain/caller_voice.py`), so there is only one copy.
  `readable` from the same file removes such marks, `<` and `>` from the greeting.
- What the history and the records keep as the greeting stays the plain text. When a greeting
  is skipped or late, and how it says that the caller talks to an AI, stays too.
- Answers, goodbyes, updates during a wait and "Are you still there?" are sent as today.
- The stand-in for the voice in `code/e2e` already says only the text between the marks of a
  simulated caller. It learns to do so for the greeting, which has no event ID and has words
  after the closing mark.

**Part 2: the shipped voice text (FR-001, FR-005, FR-006).** Both copies change in the same
way: `VOICE_INSTRUCTIONS` in `services/modality_defaults.py` and in the console's
`services/default_prompts.py`. These lines change; all others stay:

```diff
-You are the voice of this service. You talk with callers live; the application does the work.
+You are the live voice of this service; the application does the work.

-- Warm, calm and professional, like a helpful person, not a script.
+- Warm, calm and professional, not scripted.

-- After asking a question, stay silent until the caller speaks or the application sends text. Do not repeat, rephrase or follow up.
+- After a greeting, question or answer, the caller has the next turn. Silence means they are thinking: stay silent until they speak or the application sends text. Do not repeat, rephrase, add a question, start a topic or mention the silence.

-… Never answer these from your own knowledge.
+… Never answer these yourself.

-- Say text from the application naturally in your own words. Keep every fact, number and name exactly as given, and add none.
-- Say a greeting from the application without a request once, then listen.
+- Say a greeting from the application once, exactly as given.
+- Say its other text in your own words. Keep every fact, number and name exact, and add none.

-- If work failed, tell the caller briefly and offer to try again.
+- If work failed, say so briefly and offer to try again.
```

- Only the rule for silence and the greeting's line change what is asked. The other lines say
  the same in fewer words, so that the text isn't longer than today: 2,186 bytes instead of
  2,191 (issue 674 asks for this).
- The replaced text becomes the fixture `shipped_voice_texts/2027-01-01.txt`, and the hash of
  the new text is added to `SHIPPED_VOICE_HASHES`. So the replaced text and the earlier ones
  still get the words for the voice model in use. Nothing replaces a stored text.
- "Or the application sends text" keeps "Are you still there?", the goodbye and updates working.

**Documents (FR-007).** The greeting in `docs/conversation-endpoints.md` changes with part 1,
"Listening" in `docs/configuration-guide.md` with part 2.

**The test that is running.** A maintainer tests in `int` whether part 2 alone is enough.
The plan doesn't wait for it. Each part can be built, kept or reverted without the other. If
the result says that a part should go or change, the maintainer says so in the reply to the
approval question, and the plan is corrected and presented again.

Rejected alternatives are in the [research](research.md).

## Constitution Check

Checked before and after the design; no violations.

- **II**: the greeting is text of a model and stays untrusted. Marks inside it are removed, so
  it can't end the given words early. No other data goes to the voice model or the log.
- **III**: the documents change in the same commits.
- **IV, VI**: no new message, wait or service. A long greeting needs a few more parts.
- **IX**: each part begins with a test that is seen to fail.
- **X**: Standard track, because the change alters earlier requirements (FR-007 of feature 006
  and FR-009 of issue 586).
- **XI, XIII, XIV**: a person approves before any code. Separate agents review the change, and
  a person merges it.
- **XVI**: one new function and one new constant; the existing words are reused.
- **XVIII**: the instructions of the voice change, so the calls of SC-004 in `int` are the
  recorded check. Nothing is due before the approval or the merge. The result is due before a
  release beyond `int`, and a maintainer records it in the issue.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/services/speech_parts.py        # part 1: greeting_parts
code/backend/src/caller_runtime/api/voice.py                    # part 1: greet_once
code/backend/tests/contract/test_voice_endpoint.py              # part 1: regression
code/backend/tests/integration/test_live_composition.py         # part 1: expected words
code/e2e/tests/test_live_journey.py                             # part 1: stand-in for the voice
code/backend/src/caller_runtime/services/modality_defaults.py   # part 2: text and hash
code/management/management_app/services/default_prompts.py      # part 2: the same text
code/management/tests/unit/test_default_voice_rules.py          # part 2: regression
code/backend/tests/fixtures/shipped_voice_texts/2027-01-01.txt  # part 2: the replaced text
docs/conversation-endpoints.md                                  # part 1
docs/configuration-guide.md                                     # part 2
```
