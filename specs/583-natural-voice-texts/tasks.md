# Tasks: The voice keeps the caller's language, promises nothing early and reads numbers clearly

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not here.
The exact texts are in [research.md](research.md#the-new-texts). Every task changes the
console's copy (`code/management/management_app/services/default_prompts.py`) and the
runtime's copy (`code/backend/src/caller_runtime/services/modality_defaults.py`) in the same
commit, so that they stay equal.

## Phase 1: User Story 1 - The caller is understood and understands (P1)

**Goal**: The texts keep the caller's language and ask for numbers digit by digit.

**Independent test**: The regression of T001.

- [X] T001 [US1] Reproduce `r2-what-the-speaking-model-is-told` (FR-001, FR-002, FR-008) with `code/management/tests/unit/test_default_prompts.py::test_the_voice_keeps_the_callers_language_and_reads_numbers_digit_by_digit`; expected failure: the voice instructions don't contain the new language rule; fix task T002
  The test looks for the new language rule in the voice instructions and in both platform rules, for the number rule in the voice instructions, and for the rule to write numbers in digits in the voice platform rules.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_default_prompts.py -k keeps_the_callers_language` fails because the new language rule is missing.
- [X] T002 [US1] Fix `r2-what-the-speaking-model-is-told` (FR-001, FR-002, FR-008, FR-011) in `code/management/management_app/services/default_prompts.py` and `code/backend/src/caller_runtime/services/modality_defaults.py`; rerun `code/management/tests/unit/test_default_prompts.py::test_the_voice_keeps_the_callers_language_and_reads_numbers_digit_by_digit`
  Change `LANGUAGE_RULE` and add the two number rules. In the same commit, remove the test of the old language rule and its constant from `code/management/tests/unit/test_default_prompts.py` (the test of T001 covers the same three texts), add `LANGUAGE_RULE` to the equal copies in `code/backend/tests/contract/test_modality_defaults.py`, and say in `docs/configuration-guide.md`, *Voice and text behavior*, what the shipped texts ask for about language and numbers (FR-014). Don't change the test of T001.
  Check: the T001 command passes, and so do `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_default_prompts.py`, `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_modality_defaults.py` and `uv run --project code/tools --locked python code/tools/scripts/ci.py check`.

## Phase 2: User Story 2 - The voice says only what helps (P1)

**Goal**: The texts ask for a direct answer without empty phrases or early promises.

**Independent test**: The test of T003.

- [X] T003 [US2] Add the rules for answers, acknowledgements and promises (FR-003, FR-004, FR-009) to `VOICE_INSTRUCTIONS` and `VOICE_PLATFORM_RULES` in `code/management/management_app/services/default_prompts.py` and `code/backend/src/caller_runtime/services/modality_defaults.py`
  First write `test_the_voice_answers_first_and_promises_nothing_early` in `code/management/tests/unit/test_default_prompts.py`, which looks for these rules in both texts, and see it fail. In the same commit, add the behavior to `docs/configuration-guide.md` (FR-014).
  Check: the new test fails before the texts change because the rules are missing. Afterwards the three commands of T002 pass.

## Phase 3: User Story 3 - The voice listens like a person (P2)

**Goal**: The texts ask for listening sounds, patience and clean interruptions.

**Independent test**: The test of T004.

- [ ] T004 [US3] Replace the listening and interruption rules (FR-005, FR-006, FR-007) of `VOICE_INSTRUCTIONS` in `code/management/management_app/services/default_prompts.py` and `code/backend/src/caller_runtime/services/modality_defaults.py`
  First write `test_the_voice_listens_waits_and_stops_when_interrupted` in `code/management/tests/unit/test_default_prompts.py`, which looks for these rules, and see it fail. In the same commit, add the behavior to `docs/configuration-guide.md` (FR-014).
  Check: the new test fails before the texts change because the rules are missing. Afterwards the three commands of T002 pass. Step 3 of [quickstart.md](quickstart.md) shows at most 25 percent growth for both texts (FR-012) and `unchanged: True` (FR-010, FR-013).

## Dependencies and execution order

T001, T002, T003, T004, in this order, because all of them change the same files. T001 and
T002 are pushed together. Project checks must be green before merge.

After the merge and the deployment, and before the release, the maintainer repeats the 20
calls in `int` (SC-003, step 5 of [quickstart.md](quickstart.md)).
