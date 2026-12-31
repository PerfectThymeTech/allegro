# Implementation Plan: Allegro's first words react to the caller

**Branch**: `copilot/fix-allegro-check-phrase` | **Date**: 2026-12-31 | **Spec**: [#674](spec.md)

## Summary

Three small changes in the runtime, and the equal copy of one text in the console:

1. The default voice text asks for a short reaction to the caller, and allows words about
   checking only before a lookup, never in two answers in a row.
2. In a call, agents are told that words the voice has already spoken count as said.
3. Marks for known sounds are removed where the written words arrive.

Rationale: The voice does what its default text says, and that text offers only words about checking. An agent repeats that it is an AI because nothing tells it that the voice's words count. The marks come from the voice service with the written words, so only code can remove them, and one place before every reader is the smallest change.

Checks: The regression of T001 fails before the fix and passes after it. The tests named in tasks.md, ci.py check, verify_docs.py and Project checks pass. The recorded run in int with the same 20 callers follows after the merge and before the release.

Evidence: {"track":"standard","reason":"intentChanged","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 in `code/backend` (FastAPI) and `code/management` (Reflex); pytest and Ruff. No new
dependency, setting, stored field, message, log event or model request, and no change to hosting
or storage. Contracts and diagrams aren't due: no interface and no page changes.

## Design

The exact texts, their lengths and the list of sounds are in the [research](research.md).

### The default voice text (FR-001 to FR-004, FR-008, FR-012, FR-013)

- Two rules of `VOICE_INSTRUCTIONS` change: the one that asks for the answer first, and the one
  about acknowledgements. The rule about promises now also forbids to guess a result.
- To make room, a few other sentences get shorter without losing a rule. The new text has 2191
  bytes, the present one 2198.
- Unchanged: the rules for language, numbers, listening and interruptions, and the words that
  start work in the backend, which the runtime adapts to the voice model.
- The agents' rules (`VOICE_PLATFORM_RULES`) stay. They already forbid to open with "I'll check
  that".
- Both applications hold the same copy. The replaced text becomes a fixture and its hash stays
  in the list of shipped texts, so versions that stored it keep working as today.
- A version without a stored text gets the default when a call starts, and a stored text stays
  as today. So the answer to Q4 needs no code. An existing
  test (`test_only_a_shipped_voice_text_gets_the_words_for_the_model`) covers all these cases and
  takes the new fixture by itself.

### Words that count as said (FR-005, FR-006, FR-009)

- A new fixed note, `ALREADY_SAID`, joins the instructions of each agent step in a call. It
  covers only what the voice said in reply to the caller's current request. The greeting also
  says "AI", and a later question must still get an answer.
- It is sent only in calls, not in text conversations and not to the Goodbye agent. The rule
  that voice and text share (`AGENT_RULE`) stays.
- It stands before the notes that exist today (`PASSED_ON`, `ANSWER_NOW`), which stay last. Like
  them, it doesn't count toward the size limit of published instructions.
- The voice may still be speaking when the agent starts. For this, the fixed line for the voice
  (`voice_rule`) gets one sentence: if it has just said that it is an AI, it leaves that out of
  the text from the application.
- Both are fixed texts next to an editor's texts, so they also work with own texts.

### Marks for sounds (FR-007)

- A new module, `domain/sound_marks.py`, removes the known marks from a stream of pieces. The
  adapter for the voice service (`adapters/gpt_live.py`) uses one for the caller's words and one
  for Allegro's. Every reader is behind it: the page, the history, agents, judges, the record of
  a conversation and simulated callers.
- Only a known sound in square brackets is removed. Text from "[" on waits only as long as it
  can still become a known mark, and then goes out with that speaker's next piece. Other words
  are never delayed.
- Every event still yields one event. Its text can become empty: then no line is shown and it
  doesn't count as words, like a blank piece today.
- An empty piece would make `SpeechFragments` forget the caller's whole request. `api/voice.py`
  therefore doesn't pass empty pieces to it, and a test covers this.
- A mark that is still incomplete when the call ends is dropped.
- A piece may have at most 8 KiB. The adapter checks this as today, before it adds the held part,
  which is shorter than the longest mark. Real pieces are a few words.

### Time (FR-010, FR-011)

No request, wait or read is added. The note is one short paragraph in each agent step. The sound
isn't touched, and the remarks during waits keep their code.

## Check in `int` (SC-001 to SC-003)

After the merge and the deployment, and before the release, the maintainer chooses "Restore
default" where a version has a stored copy, records the run with the same 20 callers and links
the result in the pull request or the release record. It isn't a task, because it needs the
merged change. If the result falls short, the release waits or the change is reverted.

## Constitution Check

Checked before and after the design; no violations.

- **II**: the texts are fixed, contain no words of a call and grant no permission. The filter only
  removes text.
- **III**: the documents change in the same commits as the behavior.
- **VI**: a call waits for nothing new. The held text is limited to the length of a mark.
- **VII**: no log or metric changes.
- **IX**: the regression is committed and seen to fail before the fix. The other tests are
  written first within their task.
- **X**: Standard. It changes what callers hear, but no trust, permission or stored data, and
  can be undone.
- **XI, XIII, XIV**: approval comes before any code. Separate agents review the change, and a
  person merges it. No shared asset of the harness changes.
- **XVI**: one text, one note, one sentence and one small module. No new setting.
- **XVIII**: the recorded run in `int` is the manual check, with run 23 as the baseline. Nothing
  is due before approval or the merge. The result is due before the release.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/
  services/modality_defaults.py      voice text, hash of the new text
  services/conversation.py           adds the note to a step in a call
  domain/configuration.py            ALREADY_SAID
  domain/ai_introduction.py          one sentence for the voice
  domain/sound_marks.py              new: list of sounds and filter
  adapters/gpt_live.py               uses the filter
  api/voice.py                       skips empty pieces for the request
code/management/management_app/services/default_prompts.py   equal copy of the voice text
code/backend/tests/, code/management/tests/                  tests, fixture 2026-12-30.txt
docs/configuration-guide.md, docs/conversation-endpoints.md
```

## Rollback

Revert the fix commits. New calls then use the previous texts after the next deployment. No data
or configuration needs to be restored.
