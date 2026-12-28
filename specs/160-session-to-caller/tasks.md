# Tasks: Console v2 - Simulated caller from a test session

After approval, merge `main` and run T001 → T002 → T003 → T004. Each is one commit that leaves every
check green. Paths are under `code/` unless they start with `docs/`; write each task's tests first.
For every task, `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes
too. Browser tests first need `uv run --project code/tools --locked python code/tools/scripts/ci.py
frontend` once, which installs the browser. Merge `main` again before the last push. No task
runs in parallel with another.

## Phase 1: US1 - Repeat the conversation I just had (P1)

Independent test: hold a text test, choose **Make simulated caller**, check the form and save.

- [ ] T001 [US1] Let the runtime write a caller, per the
  [contract](contracts/written-caller-endpoint.md) and `WrittenCaller.name`, `WrittenCaller.summary`,
  `WrittenCaller.instructions`, `WrittenCaller.persona`, `WrittenCaller.limits` and
  `WrittenCaller.successCriteria` of [data-model.md](data-model.md#writtencaller) (FR-003 to FR-005,
  FR-009, FR-013). The new `backend/src/caller_runtime/domain/written_caller.py` holds the request, the
  fixed instructions and the answer format. `backend/src/caller_runtime/services/judging.py` and
  `backend/src/caller_runtime/api/judge.py` get one method and one path that share the sign-in, permit,
  limits and places of the next message. Add the path to `ROUTE_PATHS` in
  `backend/src/caller_runtime/metrics.py` and to `LIVE_ROUTES` in
  `backend/tests/contract/test_route_inventory.py`, and the codes of `evaluation.written_caller` to
  `backend/src/caller_runtime/observability.py`. Cover in the new
  `backend/tests/unit/test_written_caller.py`: an order and personal details in the conversation, which
  reach the model only inside the document while the instructions stay the same (SC-004); a conversation
  without an answer or with too many turns; an answer with a missing field, an extra field or too much
  text; and a full place. In `backend/tests/contract/test_judge_endpoint.py`: a missing, used and
  foreign permit, no access to stored conversations, and no text in logs (SC-005). The existing tests of
  the old path in `backend/tests/contract/test_caller_turn_endpoint.py` stay as they are. Describe the
  path in `docs/conversation-endpoints.md`.
  Check: `uv run --locked pytest tests/unit/test_written_caller.py tests/unit/test_caller_turn.py
  tests/contract/test_judge_endpoint.py tests/contract/test_caller_turn_endpoint.py
  tests/contract/test_route_inventory.py` passes in `code/backend`; the new cases fail before the
  change.
- [ ] T002 [US1] Let the callers page open its form with a written text once, per [the way to the
  form](data-model.md#way-to-the-form), `WrittenCaller.channel` and `WrittenCaller.judges` of
  [data-model.md](data-model.md#writtencaller) (FR-002, FR-006, FR-007).
  `management/management_app/state/callers.py` keeps the text with the person's key until the form takes
  it, asks about unsaved changes first, uses the empty new caller as `saved`, and empties the form after
  a reload but not after a connection loss. `management/management_app/components/caller_editor.py`
  shows the notice, which gets the focus. Its persona suggestions move to
  `management/management_app/models/evaluation.py`. Cover in the new
  `management/tests/integration/test_session_caller.py`: the filled form with the judges for voice and
  for text, and with none that fits; a judge switched off and on again; nothing stored before **Save**
  and one normal caller after it (SC-002); **Keep editing** and **Discard changes** for an existing and
  for a new unsaved caller; a list that can't be read, then **Try again**; another person and a lost
  role, which show nothing; and a load event of another page load, which empties the form, and of the
  same one, which keeps its changes. Describe it in `docs/management-frontend.md`.
  Check: `uv run --locked pytest tests/integration/test_session_caller.py tests/unit/test_security.py
  tests/browser/test_callers.py` passes in `code/management`; the new cases fail before the change.
- [ ] T003 [US1] Add the service and the page state of Test Lab, per [the conversation and the
  request](data-model.md) (FR-004, FR-008 to FR-013, FR-015, SC-001, SC-003). The new
  `management/management_app/services/session_caller.py` checks setting, role and session with
  `OwnSessions`, counts the click, takes a place, cuts the conversation, asks at most twice within 30
  seconds and checks the answer with `Caller`. `management/management_app/adapters/judge_client.py`
  sends the request. The new `management/management_app/state/session_caller.py` holds waiting and
  errors, and passes the text on to the callers page only when the page confirms its click.
  `management/management_app/composition.py` and
  `management/management_app/page_registry.py` connect them; the list of load events in
  `management/tests/unit/test_frame_components.py` follows. Extend
  `management/tests/integration/test_session_caller.py`, with a stand-in for the runtime: an unusable
  answer once and twice, also one that only `Caller` refuses; 30 seconds over, while waiting for a place
  and during the second attempt; busy, too long and unreachable; **Try again**; 51 turns; a tester, a
  lost role, a foreign and an unknown session, the last two with the same refusal; no v2 shell and no
  evaluation setting, which call no runtime; an older runtime that answers 404; the tries shared with
  **Try it**; a second click, a new session and leaving while it runs, whose late answers are dropped;
  a ready caller that is confirmed late, twice or with another number, which opens nothing more;
  and no text in logs, audit records or the address after a result, an error and a malformed event
  (SC-005). Use events and a test clock, not real waits. Describe the rules in `docs/security.md` and
  `docs/configuration-guide.md`.
  Check: `uv run --locked pytest tests/integration/test_session_caller.py
  tests/integration/test_turn_judging.py tests/integration/test_caller_tries.py
  tests/integration/test_live_composition.py tests/unit/test_frame_components.py
  tests/unit/test_security.py` passes in `code/management`; the new cases fail before the change.
- [ ] T004 [US1] Place the button in Test Lab as the spec's visual decision says (FR-001, FR-010,
  FR-011, FR-014, FR-015). The new `management/management_app/components/session_caller.py` shows the
  button, its reason, waiting and errors, and the new
  `management/management_app/components/session_caller_js.py` turns it on, sends the conversation read
  by the existing `labTranscript`, and keeps the page's own 30-second clock.
  `management/management_app/pages/test_lab.py` and
  `management/management_app/components/lab_audio_js.py` only place and connect it. Extend the stand-in
  in `management/tests/editor_app.py`. Add one keyboard journey in the new
  `management/tests/browser/test_session_caller.py`, in both themes and at 320 px: the button without an
  answer; an error, then **Try again** while the test goes on; the waiting text; the filled form with
  the notice; leaving it with the usual question; then a second try from a test that has ended, with
  the **New session** dialog open when the form arrives, which closes it; and **Save**. One more browser
  test holds back the server's answer and moves the browser's clock on: the error appears, and the late
  answer opens no form (SC-001). A tester and a
  console without the setting have no button, and the pull request changes nothing under `code/infra`
  and no setting. Wait only for what the page shows. Update `docs/architecture.md` with the diagram,
  `docs/management-frontend.md` and `docs/testing.md`.
  Check: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test` passes; the
  journey fails before the change.
