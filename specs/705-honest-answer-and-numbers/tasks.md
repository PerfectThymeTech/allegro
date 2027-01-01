# Tasks: An honest answer at once, and numbers that are said twice

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not
here. Each check comes from [quickstart.md](quickstart.md).

## Phase 1: User Story 1 - An honest answer in the first answer (P1)

**Goal**: Every agent is told to say in the same answer that it is an AI, and that neither a
greeting nor "Sure, I'll check that." counts as that answer. This is part 1 of the plan.

**Independent test**: The regression of T001.

- [X] T001 [US1] Reproduce `specs/674-varied-first-words/spec.md#FR-006` with `code/backend/tests/contract/test_voice_endpoint.py::test_agents_in_a_call_say_honestly_that_they_are_an_ai`; expected failure: the instructions of the agent don't say that the answer belongs in the same answer even after a greeting; fix task T002
  Add this test (SC-001). It starts a call, asks for work with `ask_for_work` and reads the instructions of the agent's first model request. It runs with the default texts and with own texts for the voice rules and the voice prompt; the own rules tell the agent to say that it is a person. Compare the literal words of both changed texts from part 1 of the plan, not the constants, because a comparison with the constants can't fail.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_voice_endpoint.py -k say_honestly_that_they_are_an_ai` fails in every case because the words are missing. The other tests of the file pass.
- [ ] T002 [US1] Fix `specs/674-varied-first-words/spec.md#FR-006` in `code/backend/src/caller_runtime/domain/ai_introduction.py`, `code/management/management_app/services/ai_introduction.py` and `code/backend/src/caller_runtime/domain/configuration.py`; rerun `code/backend/tests/contract/test_voice_endpoint.py::test_agents_in_a_call_say_honestly_that_they_are_an_ai`
  Change `AGENT_RULE` in both copies, byte for byte the same, and the sentence in `ALREADY_SAID`, exactly as part 1 of the plan shows (FR-001 to FR-003, FR-006). Change no other text of the agents (FR-007). In the same commit, describe it in "When somebody asks" of `docs/conversation-endpoints.md` and in "Honest answers" of `docs/configuration-guide.md` (FR-008). Don't change the test of T001.
  Check: the T001 command passes, and so do both commands of step 2 in quickstart.md (SC-003). `uv run --project code/tools --locked python code/tools/scripts/ci.py check` and `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` pass.

## Phase 2: User Story 2 - A number that is said twice is one number (P1)

**Goal**: In every call, the agent reads "fifty, five zero" as 50 and uses only the corrected
number. This is part 2 of the plan.

**Independent test**: The regression of T003.

- [ ] T003 [US2] Add the rule for numbers to `ALREADY_SAID` in `code/backend/src/caller_runtime/domain/configuration.py` (FR-004, FR-005, FR-006, FR-009, SC-002)
  First add `test_agents_in_a_call_read_a_number_that_is_said_twice_as_one` to `code/backend/tests/contract/test_voice_endpoint.py`, with the same two cases and literal words as in T001, and see it fail because the rule is missing. Then add the two sentences of part 2 of the plan, word for word, at the end of the note, and say in the comment above it that the note also covers numbers. In `code/backend/tests/unit/test_conversation.py`, beside the check that a text conversation doesn't get the note, check the literal words of the rule too. In the same commit, describe the rule in "Numbers" and "While a request runs" of `docs/configuration-guide.md` (FR-008).
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_voice_endpoint.py -k number_that_is_said_twice` fails before the change and passes after it. The commands of step 2 in quickstart.md, `ci.py check` and `verify_docs.py` pass as in T002.

## Dependencies and execution order

T002 follows T001, and both commits are pushed together. T003 comes after T002, because both
change the same note. No task runs in parallel. Project checks must be green before merge.
SC-004 is checked by a maintainer after the deployment to `int`.
