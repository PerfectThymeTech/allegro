# Tasks: The end of a voice call shows the right result and every word

**Input**: [spec](spec.md) and [plan](plan.md)

This is one piece of work. It has two lines because a correction needs a failing
test and its linked fix. Record observed results in the ledger, not here.

- [X] T001 [US1] Reproduce `FR-007` (FR-001) with `code/management/tests/integration/test_voice_calls.py::test_the_first_reason_stays_the_result_while_the_last_parts_are_stored`; expected failure: the result is `error` instead of `minute_limit`; fix task T002
  The storage pauses, the time is up, and then an error, **End call** or a new live version follows; the storage goes on (FR-001, FR-002, FR-004). A table in `code/management/tests/unit/test_voice_conversation.py` covers which endings keep the open part (FR-003). Check: both tests fail before T002.
- [ ] T002 [US1] Fix `FR-007` (FR-001) in `code/management/management_app/services/voice_conversation.py`; rerun `code/management/tests/integration/test_voice_calls.py::test_the_first_reason_stays_the_result_while_the_last_parts_are_stored`
  Also store the parts beside the call in `code/management/management_app/services/caller_tries.py`, and correct `docs/management-frontend.md` and `docs/architecture.md` (FR-005), as the plan describes. Don't change the tests of T001. Check: the three test files in `quickstart.md` and `ci.py check` pass.
