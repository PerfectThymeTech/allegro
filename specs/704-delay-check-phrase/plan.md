# Implementation Plan: The voice no longer announces a check before its answers

**Branch**: `copilot/fix-redundant-check-voice-prompts` | **Date**: 2027-01-02 | **Spec**: [#704](spec.md)

## Summary

Two lines of the shipped voice text change, in both copies. Everything that the first design
added for the setting `acknowledgement_delay_ms` is already removed: `code/` and `docs/` equal
`main`. The second line then got a clearer wording, which replaces the unreleased one.

Rationale: The voice text caused the announcement, and two recorded rounds in int show that a stricter text stops it. It needs no setting, no new code and no change in the connection, and it was tried with real calls before this plan.

Checks: The regression in quickstart.md fails before the change and passes after it. The tests for equal copies, shipped texts, size and voice starts pass, and the repository check, the docs check and Project checks pass.

Evidence: {"track": "standard", "reason": "intentChanged, interface", "required": ["spec", "ledger", "scope", "expected outcome", "requirement link", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "contract", "compatibility", "tasks", "reproducer and linked fix", "failed reproduction", "passing regression", "current scope"]}

## Technical Context

Python 3.15 in `code/backend` (FastAPI) and `code/management` (Reflex), as today. No new
dependency, setting, message, stored field or service.

## Design

1. **The text.** In `VOICE_INSTRUCTIONS`, the two lines of
   [contracts/voice-text.md](contracts/voice-text.md) replace the present ones at the same place.
   Both copies stay byte for byte the same. The text grows from 2,186 to 2,393 bytes.
2. **Earlier texts.** The text on `main` is the fixture `2027-01-02.txt`, and the hash of the new
   text is the last entry of `SHIPPED_VOICE_HASHES`. It replaces the hash of the unreleased text.
   A trial version in `int` that stores that text counts as an editor's own. Without the hash of
   the new text, the runtime would
   take the new text for an editor's own and leave out the language of the call.
3. **The limit.** The test that compares with the replaced text becomes a fixed limit of 2,400
   bytes. Only 7 bytes are left, so the next addition must shorten something else.
4. **The test of the wording** compares both new lines and checks that the old ones are gone.
5. **The document.** The paragraph *Answers* in `docs/configuration-guide.md` says: one to four
   words, no announcement, and no other own words until the application sends text. The remarks
   during a longer wait are still spoken. It keeps the note about *Restore default*.

The old words appear nowhere else. All tests were searched, also `tests/load` and
`tests/contract/test_gpt_live.py`; they use the constant, not the words.

## Constitution Check

Checked before and after the design; no violations.

- **II, IV, VI, VII**: no new data, permission, service, wait or log entry.
- **III**: the document changes in the same commit.
- **IX**: the work begins with a test that is seen to fail.
- **X**: Standard track, because the intent of issue 674 changes.
- **XI, XIII, XIV**: a person approves before the text changes; others review and merge.
- **XVI**: no new function or constant.
- **XVIII**: the recorded rounds in issue 704 are the evaluation of this text (20 of 20 callers
  reached their goal). Their second line said "until the result comes". A longer form of the
  final line was tried in two calls with a slow answer. SC-003 repeats the round after the
  deployment, before a release beyond `int`.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/services/modality_defaults.py     # text and hash
code/management/management_app/services/default_prompts.py        # the same text
code/management/tests/unit/test_default_voice_rules.py            # regression
code/backend/tests/contract/test_modality_defaults.py             # limit
code/backend/tests/fixtures/shipped_voice_texts/2027-01-02.txt    # replaced text
docs/configuration-guide.md                                       # paragraph Answers
```

## Rollback

Revert the two lines in both copies, but keep the new text recognized as shipped: a version that
stored it keeps it until *Restore default* and publishing, and without its hash it would count as
an editor's own text.
