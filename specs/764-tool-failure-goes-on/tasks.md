# Tasks: A tool that fails doesn't end the conversation

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here.

## Phase 1: User Story 1 - The conversation goes on (P1)

**Goal**: A failed tool leads to an answer, and the next question with the same tool works.

**Independent test**: The regression of T001.

- [X] T001 [US1] Reproduce the fault against `docs/acceptance/requirements.md#L60` (FR-001, FR-002, FR-003) with `code/backend/tests/unit/test_tool_failure.py::test_a_failed_tool_never_ends_the_conversation`; expected failure: in all six cases the turn ends with the error `work_unavailable` instead of an answer; fix task T002
  The new file uses the fixtures of `test_console_tools.py`, but the real `ConversationCapabilityClient` with a transport that fails. The cases are a time limit, an error response and an unreachable console, each by text and by voice. Each case expects an answer, the first text of the plan as the result of the call, and no word from the failure in it. Then a second question with the same tool gets its result (SC-001).
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_tool_failure.py`. All six cases fail because of the error.

## Phase 2: User Stories 1, 2 and 3 - Failed calls, time limits and changing tools (P1)

**Goal**: The agent hears of every failed call, answers in time, and nothing is done twice.

**Independent test**: The regression passes, and so do the cases for time, steps and changing tools.

- [X] T002 [US1] [US2] [US3] Fix the fault against `docs/acceptance/requirements.md#L60` (FR-001 to FR-009, FR-011) in `code/backend/src/caller_runtime/services/conversation.py`, `code/backend/src/caller_runtime/services/delegation.py` and `code/backend/src/caller_runtime/adapters/capability_client.py`; rerun `code/backend/tests/unit/test_tool_failure.py::test_a_failed_tool_never_ends_the_conversation`
  Implement the design of the plan with its texts. Don't change the file of T001.
  In `code/backend/tests/unit/test_console_tools.py`, by text and by voice, cover: every code and its text, an unexpected error and unusable inputs, without a word of the error (FR-002); two tools that never answer get 10 and 5 seconds and the answer comes at least 5 seconds before the limit (SC-002); no time left, so no call is made; the same call in another order of its inputs is made twice, not three times (FR-004); a tool that fails until the last steps, and one that fails there for the first time (edge cases); two calls in one step; a stop, an expiry and a newer request during the call still end the work (FR-009); and the recorded outcome of a failed call (FR-008).
  In `code/backend/tests/unit/test_conversation.py`, extend the test of the client that the plan lists: a tool that only reads is closed and called again, also after an interruption (edge case); a changing tool is sent once, and the next call of any tool is refused (SC-003, FR-005); a store that fails while closing, and then works again; the end of the session while an attempt is being closed.
  Change the other existing tests exactly as the plan lists them, in `code/backend/tests/contract/test_voice_endpoint.py` and, under `code/backend/tests/integration/`, in `test_tool_status.py`, `test_conversation.py` and `test_handover_way_back.py`. The remarks (FR-007) and the count of unanswered requests (FR-011) keep their tests unchanged. If #757 is merged by then, add a case that a failed tool doesn't count.
  Check: the command of T001 passes, and so does `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_console_tools.py tests/unit/test_conversation.py tests/integration/test_tool_status.py tests/integration/test_voice_wait_feedback.py`. The two tests that the plan lists in `test_voice_endpoint.py` pass when they run alone by name; the whole file is left to Project checks. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes before the push. Count the new lines of product code for SC-004.

## Phase 3: User Stories 1, 2 and 3 - The documents (P1)

**Goal**: The documents describe the new rule.

**Independent test**: The docs check passes.

- [X] T003 [US1] [US2] [US3] Describe the rule and the time limits (FR-010) in `docs/conversation-endpoints.md` and `docs/runbooks/capabilities.md`
  Change what the plan lists under Documents, and every other sentence in `docs/` that says a failed tool ends the turn.
  Check: in a new environment, `uv run --project code/tools --locked python code/tools/scripts/ci.py frontend` prepares the browser. `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` passes.

## Dependencies and execution order

T001, T002 and T003 follow each other. T001 and T002 are pushed together. Project checks must be
green before merge. The check in Test Lab is due before a release beyond `int`, as the plan says.

## Phase 4: Convergence

- [X] T004 [US2] Show by voice that the remarks continue while a tool is slow, per FR-007 (missing)
  Add a case to `code/backend/tests/integration/test_voice_wait_feedback.py` in which the tool, not the model, makes the caller wait, and then fails. The existing cases stay unchanged.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_voice_wait_feedback.py` passes. The case expects several remarks before the tool fails, then the answer once, and no remark after it.
- [ ] T005 [US1] Show that the measured times keep a failed call, per FR-008 (missing)
  Extend the case of a failed tool in `code/backend/tests/integration/test_tool_status.py`.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_tool_status.py` passes. The case fails when the failed call isn't recorded in the times of the turn.
- [ ] T006 [US1] Send a failed tool call through the real runtime and the real console, per FR-001 (missing)
  Add a case to `code/e2e/tests/test_live_journey.py`. Only the external tool and its reviewed address are stand-ins: the tool fails for the first question and works for the second.
  Check: `uv run --directory code/e2e --locked python -m pytest -q tests/test_live_journey.py -k tool` passes. Both questions get an answer, the agent hears the text of the plan for the first, and the console admits one call for each question.
