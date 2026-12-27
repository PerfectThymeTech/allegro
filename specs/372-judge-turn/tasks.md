# Tasks: Console v2 - Judge a turn in Test Lab

After approval, merge `main` and run T001 → T002 → T003 → T004. Each is one commit that leaves every
check green. Paths are under `code/` unless they start with `docs/`; write each task's tests first.
For every task, `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes
too. Merge `main` again before the last push.

## Phase 1: US2 - See the timing of every text turn (P3)

First, because judges need the timing. Independent test: a text turn whose timing comes before its
text shows it.

- [X] T001 [US2] Match timing that arrives before the ID of its reply is known (FR-014, SC-006). In
  `management/management_app/components/lab_turns_js.py` keep unmatched timing until the reply's ID
  is known, as [decided](research.md#timing-before-the-text), also for a reply without text and for a
  stop; for that, `management/management_app/components/lab_audio_js.py` passes on the ID of a reply
  that ends. One table of cases in
  `management/tests/browser/test_test_lab.py`: timing before the text, a reply without text, a stop
  before the first word, the greeting, and an unknown reply. The last two show no timing.
  Check: `uv run --locked pytest tests/browser/test_test_lab.py` passes in `code/management`; the
  first three cases fail before the change.

## Phase 2: US1 - Ask the judges about an answer (P1)

Independent test: hold a text test, judge a turn and read the results.

- [ ] T002 [US1] Let the runtime judge a turn without a stored trace, per the
  [contract](contracts/judge-endpoint.md) and `Step.kind`, `Step.agentId`, `Step.tool`,
  `Step.failed`, `Step.from`, `Step.to` and `Step.applied` of [data-model.md](data-model.md#step)
  (FR-004, FR-007, FR-012). `backend/src/caller_runtime/domain/judging.py` gets the optional field
  and the fixed sentences; `backend/src/caller_runtime/services/judging.py` reads no history when the
  field is there. Cover in `backend/tests/unit/test_judging.py`: a rule with an allowed, a not
  assigned and a failed call; the instructions and document of a model judge with and without the
  trace, and for both scales; steps that are missing or not asked for; an order in the transcript, which stays data
  (SC-004); and requests without the field, whose instructions and document stay the same. In
  `backend/tests/contract/test_judge_endpoint.py`: no access to the history, and no text in logs.
  Describe the field in `docs/conversation-endpoints.md`.
  Check: `uv run --locked pytest tests/unit/test_judging.py tests/contract/test_judge_endpoint.py`
  passes in `code/backend`; the new cases fail before the change.
- [ ] T003 [US1] Add the service and the page state, per `OwnSession.sessionId`, `OwnSession.person`,
  `OwnSession.channel`, `JudgedTurn.turn` and `JudgedTurn.rows` of [data-model.md](data-model.md).
  `management/management_app/services/turn_judging.py` chooses the judges, notes own sessions, checks
  role, setting and session, and builds the requests; tries, places, attempts and time stay shared in
  `management/management_app/services/judging.py`. `management/management_app/adapters/text_relay.py`
  and `management/management_app/adapters/test_session_client.py` note a session that is ready,
  `management/management_app/composition.py` connects them.
  `management/management_app/state/test_session.py` keeps the assigned read-only tools of the running
  version, and `management/management_app/state/turn_judging.py` holds the results by turn
  (FR-002, FR-004 to FR-013, FR-016, SC-002, SC-003, SC-005). Cover in the new
  `management/tests/integration/test_turn_judging.py`, with a stand-in for the runtime: which judges
  are asked, with an archived one, one for the other channel, one that needs a case and an eleventh;
  an error that counts neither way, and its **Retry**; missing and cut off timing; a conversation
  that is too long; the 20 turns; the 10 tries, shared with **Try it**, where neither a refused click
  nor **Retry** counts as a turn; another turn selected while judges run; a new session while judges
  run, whose late results are dropped, and the same after leaving the page; a turn of a session that
  has ended but is still shown; a tester, an editor who loses the role, a foreign and an
  unknown session, the last two with the same refusal; no evaluation setting; and no text or reason
  in logs or audit records after a result, an error and a malformed event. Use events, not real
  waits. The tests of runs and **Try it** stay as they are.
  Check: `uv run --locked pytest tests/integration/test_turn_judging.py
  tests/integration/test_judging.py tests/unit/test_test_session_state.py` passes in
  `code/management`; the new cases fail before the change.
- [ ] T004 [US1] Place the section in the Trace tab.
  `management/management_app/components/turn_judging.py` shows it as the spec's visual decision says,
  and `management/management_app/components/turn_judging_js.py` tells the state which turn is selected
  and sends text and timing after a click (FR-001, FR-003, FR-005, FR-006, FR-009, FR-011, FR-015,
  SC-001). `management/management_app/pages/test_lab.py` and
  `management/management_app/components/lab_audio_js.py` only place and connect it. Start
  `management/tests/browser/test_turn_judging.py` with one keyboard journey in both themes and at
  320 px: a turn without an answer; judge a turn with a pass, a fail and an error; **Retry**; another
  turn and back; no fitting judge with the link; the end announced once; everything gone after a new
  session and after a reload; and no section for a tester or without the setting. Wait only for what
  the page shows. Update `docs/architecture.md` with the diagram, `docs/management-frontend.md`,
  `docs/configuration-guide.md`, `docs/security.md` and `docs/testing.md`.
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test` passes; the
  journey fails before the change.
