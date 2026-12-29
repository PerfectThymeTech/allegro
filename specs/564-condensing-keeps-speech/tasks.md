# Tasks: Words spoken while a long call is condensed stay in the history

**Input**: [spec](spec.md) and [plan](plan.md)

**Before T001**: [#558](https://github.com/PerfectThymeTech/allegro/pull/558) is in `main`,
and `main` is merged into this branch.

Run the commands from the repository root. Record observed results in the ledger, not
here.

## Phase 1: User Story 1 - The agent knows what I said in the meantime (P1)

**Goal**: Words recorded while the account is written are in the history afterwards, in
the order of the call.

**Independent test**: The regression of T001.

- [X] T001 [US1] Reproduce `recording` (FR-001) with `code/backend/tests/integration/test_voice_delegation_context.py::test_words_spoken_while_the_history_is_condensed_reach_the_agent`; expected failure: `[Caller, spoken] Please change my` is missing from the agent's input; fix task T002
  Hold the model call that writes the account open. Meanwhile, record words of the caller, of the voice assistant and of the caller again, and let the speaker change once more, so that all three are recorded. Then let the call finish. The agent's next input must contain all three in the order of the call (SC-001).
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_voice_delegation_context.py -k while_the_history_is_condensed` fails because these words are missing.
- [ ] T002 [US1] Fix `recording` (FR-001) in `code/backend/src/caller_runtime/services/condensing.py`; rerun `code/backend/tests/integration/test_voice_delegation_context.py::test_words_spoken_while_the_history_is_condensed_reach_the_agent`
  Change `condensed` as the plan describes (FR-002). In the same commit, add to `code/backend/tests/integration/test_voice_delegation_context.py`: the next request ends before the caller's words are complete, and only its last words get the mark (FR-003). Add to `code/backend/tests/unit/test_condensing.py`: nothing recorded in the meantime (FR-004); late words that began before entries that stay (FR-001); late words that began within the condensed part, one of them with the same text and time as a condensed entry (FR-002); late words that take the new history over 256 KiB, which ends with `conversation_context_limit` (FR-004); and late words that fill the history to 2,048 entries, where condensing succeeds (FR-004). Say in the paragraph *Condensing* of `docs/conversation-endpoints.md` that words recorded in the meantime stay verbatim, in the order of the call. Don't change the test of T001.
  Check: the T001 command passes, and so does `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_condensing.py tests/unit/test_shared_history.py tests/unit/test_conversation.py tests/integration tests/contract/test_voice_endpoint.py`. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes before the push.

## Dependencies and execution order

T002 follows T001, and both commits are pushed together. Project checks must be green
before merge.
