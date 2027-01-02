# Tasks: The voice no longer announces a check before its answers

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not here.
T001 to T004 belonged to the dropped setting. Their code is removed, and their numbers aren't
used again.

## Phase 1: User Story 1 - The answer comes without an announcement (P1)

**Goal**: The shipped voice text asks for a short reaction and forbids the announcement.

**Independent test**: The regression of T005.

- [X] T005 [US1] Reproduce `specs/674-varied-first-words/spec.md#FR-002` with `code/management/tests/unit/test_default_voice_rules.py::test_the_voice_only_reacts_in_a_few_words_and_announces_no_check`; expected failure: the shipped voice text lacks the two new lines and still allows a mention of checking; fix task T006
  This test replaces `test_the_voice_reacts_first_and_mentions_checking_only_before_a_lookup`. Compare both lines of contracts/voice-text.md word for word, keep the check of the line "Never promise or guess", and check that "Mention checking" is gone (SC-001).
  Check: step 1 of quickstart.md fails for this reason only.
- [X] T006 [US1] Fix `specs/674-varied-first-words/spec.md#FR-002` (FR-001 to FR-006 of this spec) in `code/backend/src/caller_runtime/services/modality_defaults.py` and `code/management/management_app/services/default_prompts.py`; rerun `code/management/tests/unit/test_default_voice_rules.py::test_the_voice_only_reacts_in_a_few_words_and_announces_no_check`
  In the same commit, save the replaced text as `code/backend/tests/fixtures/shipped_voice_texts/2027-01-02.txt`, add the new hash to `SHIPPED_VOICE_HASHES`, turn `test_the_shipped_voice_text_is_not_longer_than_the_one_it_replaced` in `code/backend/tests/contract/test_modality_defaults.py` into a fixed limit of 2,400 bytes, and update the paragraph *Answers* in `docs/configuration-guide.md`. Don't change the test of T005.
  Check: steps 1 to 4 of quickstart.md pass (SC-001, SC-002).
- [X] T007 [US1] Change the second line in `code/management/tests/unit/test_default_voice_rules.py::test_the_voice_only_reacts_in_a_few_words_and_announces_no_check` to the final wording of contracts/voice-text.md, word for word (SC-001)
  Check: step 1 of quickstart.md fails for this reason only. Record it as the new reproduction.
- [ ] T008 [US1] Change the second line to the same wording in `code/backend/src/caller_runtime/services/modality_defaults.py` and `code/management/management_app/services/default_prompts.py` (FR-001 to FR-006)
  In the same commit, replace the last hash in `SHIPPED_VOICE_HASHES`, which belongs to an unreleased text, and say in the paragraph *Answers* of `docs/configuration-guide.md` that the rule is about the voice's own words and that the remarks during a longer wait are still spoken. Keep the fixture `2027-01-02.txt`, the limit of 2,400 bytes and the test of T007.
  Check: steps 1 to 4 of quickstart.md pass, and the text has 2,393 bytes (SC-001, SC-002).

## Dependencies and execution order

T006 follows T005, and T008 follows T007. T007 and T008 are pushed together. Project checks must be green before the
merge. A maintainer checks SC-003 after the deployment to `int`; it is due before a release beyond
`int`, not before the merge.
