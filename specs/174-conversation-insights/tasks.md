# Tasks: Console v2 · Conversations: insights

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md) and
[quickstart.md](quickstart.md)

Tests come first in each task and fail before the code is written. Each task is one pushed commit, and its check
includes `ci.py check`. Results go to the ledger with `gates.py log`, never into this file. `main` is merged before
T001.

## Phase 1: User Stories 1, 2 and 3 — Rules and calculation (P1, P2)

- [X] T001 [US1] [US2] [US3] Both rules and the shared calculation in `code/management/management_app/services/conversation_insights.py`, with its log event in `code/management/management_app/observability.py`
  - Tests first in `code/management/tests/unit/test_conversation_insights.py`:
    - Interruptions: exactly 10 % and just below it, 50 and 49 conversations on each side, no revision before, no
      interruptions before, and an interruption before and after a handover.
    - Moves: 5 and 4 conversations, a return to the same community, a refused handover, and a conversation counted once.
    - Tests are left out as soon as there is a real conversation. The three largest effects are chosen across both rules.
    - Reading: never two reads at once, a pause between pages, a skipped rule beside a finished one without a
      cancelled page, and a failed read that isn't kept.
    - One calculation for users who come together, none within the hour, a new one for a new live revision, and
      **Retry** as in Q4.
    - A user without the role is refused before and after waiting, also with a kept result.
    - The log event has only the rule, the outcome, the number of findings and the duration.
  - Check: `uv run --locked pytest tests/unit/test_conversation_insights.py` in `code/management`.

## Phase 2: User Stories 1, 2 and 3 — Card (P1, P2)

- [X] T002 [US1] [US2] [US3] The card with its actions in `code/management/management_app/state/conversation_insights.py`, `code/management/management_app/state/conversations.py`, `code/management/management_app/pages/conversations.py` and `code/management/management_app/composition.py`, with stand-ins in `code/management/tests/editor_app.py`
  - Tests first:
    - `code/management/tests/unit/test_conversations_state.py`: a finding replaces the filters with its community and
      revision and the last seven days, also for an agent without a community. A position that doesn't exist changes
      nothing.
    - `code/management/tests/browser/test_conversations.py`: one keyboard journey in both themes and at 320 px with axe:
      both findings, **Show conversations** with the focus after it, **Open Routing**, nothing found, and a failure
      with **Retry** while the list works. A tester who can't open Studio has no **Open Routing**. No ID reaches the
      browser with a finding, except the Routing agent in its link.
  - Check: both files, and the existing tests of the Conversations page.

## Phase 3: User Stories 1, 2 and 3 — Documents and proof

- [ ] T003 [US1] [US2] [US3] Documents and proof in `docs/management-frontend.md`, `docs/runbooks/monitoring.md` and `docs/testing.md`
  - Describe the card, both rules, the limits, the hour, the skipped rule and what the numbers leave out. Add the log
    event and the tests.
  - Check: every step of [quickstart.md](quickstart.md), with screenshots of the card in both themes and at 320 px on
    the pull request.

## Coverage

| Task | Requirements and success criteria |
| --- | --- |
| T001 | FR-001 to FR-006, FR-007 (sentences), FR-011 to FR-014, SC-001, SC-004, SC-005 |
| T002 | FR-007 to FR-010, FR-013, FR-015, FR-016, SC-002, SC-003, SC-005 |
| T003 | FR-006 and FR-017 (documents), FR-016 (proof) |

**Order**: T001, T002, T003. Each task needs the one before it. T001 alone can be tested without the page.
