# Tasks: An agent can return to its own team

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [research.md](research.md)

Run the commands from the repository root. Record observed results with `gates.py log`, not here.
`<pytest>` is `uv run --directory code/backend --no-sync python -m pytest -q`, and `<ci>` is
`uv run --project code/tools --locked python code/tools/scripts/ci.py`. The quick check `<ci> check` and the
whole suite `Project checks` are named in `.github/copilot-instructions.md`.

## Phase 1: User Story 1 - Change the topic within one community (P1), and User Story 3 - See the way back in Agent Studio (P2)

**Goal**: An agent can hand over to the entry agent of its community without an arrow, and the tab shows it.
Both stories are in one task, because the shared examples compare the runtime with the tab.

**Independent test**: Steps 1 and 2 of [quickstart.md](quickstart.md).

- [X] T001 [US1] Reproduce the missing way back, `specs/007-shared-conversation-history/contracts/handover.md#shipped-handover-rules`, with the new test `code/backend/tests/integration/test_handover_return.py::test_an_agent_returns_to_the_entry_agent_of_its_community`; expected failure: no handover to the entry agent is offered, so the request stays with the agent; fix task T002
  - The test uses communities like those of R16, with an arrow only from Billing Desk to Order Status and from Tech Desk to Device Repair. The second agent answers first, then the caller asks for the entry agent's topic. Cases: both communities, in text and voice. It expects that the entry agent gets the request with the whole history, answers it, and that the handover is recorded as `peer`.
  - Check: `<pytest> tests/integration/test_handover_return.py` fails in all four cases, only because the handover isn't offered. `<ci> check` passes.
- [ ] T002 [US1] [US3] Fix `specs/007-shared-conversation-history/contracts/handover.md#shipped-handover-rules` with the way back in `code/backend/src/caller_runtime/services/handover_rules.py` and its row in `code/management/management_app/services/handover_rows.py`, and rerun `code/backend/tests/integration/test_handover_return.py::test_an_agent_returns_to_the_entry_agent_of_its_community` (FR-001 to FR-004, FR-006, FR-007, FR-009; design steps 1, 2 and 5)
  - Tests first. `code/contracts/handover_vectors.py`: examples without an arrow to the entry agent, with one, in a community that isn't routable, and with an entry agent that is disabled, missing or in another community. Both applications already compare themselves with these examples.
  - `code/backend/tests/unit/test_handover_rules.py`: the entry agent is offered once and never to itself. `Destination.description` in [data-model.md](data-model.md) ends with the sentence of R2, with and without an arrow, also when it is cut. `Destination.optional` in [data-model.md](data-model.md) is true for the way back and false for an arrow. The way back is the last entry, and all other entries keep their name, order, path and text. `test_descriptions_are_the_agent_description_or_name_cut_to_1000_characters` gets the new text.
  - `code/backend/tests/unit/test_conversation.py`: the way back is left out only when the model request would be too large, all other handovers stay, and `test.routing.offer` is logged, also when Routing left out the same number of agents just before.
  - `test_handover_return.py`: a revision that was stored before the change offers the way back, the entry agent hands on along its arrow, and a handover to an agent of its community without an arrow is still refused.
  - `code/management/tests/unit/test_handover_rows.py`: the row as in [data-model.md](data-model.md), each reason why it isn't offered, one row with an arrow, the locked row again after removing the arrow, and an unchanged number of removable handovers.
  - `code/management/tests/browser/test_studio_inspector.py`: the locked row with its texts, without a focus stop and without overflow at 320 px.
  - Then change both files, their descriptions at the top, the remembered number of agents left out in `code/backend/src/caller_runtime/services/conversation.py`, and other existing tests only where they list the handovers or rows of an agent and the new one is missing.
  - Check: steps 1 to 3 of [quickstart.md](quickstart.md) and `<pytest> tests/unit tests/contract tests/integration tests/load/test_handover_capacity.py` pass.

## Phase 2: User Story 2 - No passing back and forth (P1)

**Goal**: A request that nobody can handle ends with an honest answer, not with an error.

**Independent test**: Step 1 of [quickstart.md](quickstart.md), with two agents that hand over again and again.

- [ ] T003 [US2] Tell agents that a request was passed on, and keep the last step for the answer, in `code/backend/src/caller_runtime/services/conversation.py` and `code/backend/src/caller_runtime/services/delegation.py` (FR-005, FR-010, SC-002; design steps 3 and 4, `WorkItem.passed_on` and the table of steps in [data-model.md](data-model.md))
  - Tests first, in text and voice, in `code/backend/tests/integration/test_handover_return.py`. The sentence of design step 3: it is there from the first handover of an ordinary agent, is missing when only Routing or Welcome had the request and in the next request, appears with the stored rules of an older revision, and counts toward the size of the model request.
  - The step limit: two agents hand over until step 7. This step offers no handover and no tool, asks for an answer, and the caller gets that answer without an error. The next request is answered with all handovers. A first handover isn't offered at step 7 either, and tools stay there for a request that wasn't handed on.
  - A request with two parts can go back for the second part before step 7. If Routing answers at step 7 or 8 during a transfer, its next request is offered every community; if it asks a question earlier, the transfer goes on.
  - A failing model in the last step still gives today's message. Goodbye isn't told anything.
  - `code/backend/tests/integration/test_handover_boundaries.py`, `test_a_handover_past_the_step_limit_is_refused_and_recorded`: change it as the plan explains, to an answer without an error. Add a unit test in `code/backend/tests/unit/test_conversation.py` that a handover past the limit is still refused as `refused_step_limit`.
  - `test_text_executor_applies_an_sdk_handoff_and_the_destination_sees_everything` and `test_a3_after_a_transfer_through_routing_billing_sees_the_earlier_billing_exchange` in `code/backend/tests/unit/test_conversation.py` get the new instructions. Their checks of history, access and isolation stay.
  - `test_a_voice_test_shows_the_agent_and_the_tool_only_in_the_console` in the same file: its model double answers in step 7 without looking for a tool first. Its checks stay.
  - Check: `<pytest> tests/unit tests/integration/test_handover_return.py tests/integration/test_handover_boundaries.py tests/integration/test_handover_paths.py tests/load/test_handover_capacity.py` and `<ci> check` pass.

## Phase 3: Documentation

- [ ] T004 Describe the way back in `docs/configuration-guide.md`, `docs/conversation-endpoints.md`, `docs/management-frontend.md`, `docs/runbooks/communities.md` and `docs/runbooks/monitoring.md` (FR-008; design step 6)
  - The guide: the locked row, the rule under *Handovers*, and in the notice for editors that a missing arrow doesn't keep an agent from its entry agent, and that disabling the entry agent does. *Prompt stack* says that the runtime adds a short text when a request was passed on, which the tab doesn't show.
  - The endpoint description: the `peer` row of the table, the place of the way back in the list and when it is left out, the sentence about a request that was passed on, what happens at the step limit, and that a slow model or tool still gives today's message. The console description: the new row.
  - The runbooks: what an agent is offered, that a loop now shows as repeated `applied` handovers and not as `refused_step_limit`, and that `test.routing.offer` also counts a way back that was left out.
  - Check: `<ci> check` passes, and a read of the five documents finds no sentence that says that an agent needs an arrow to reach its entry agent.

## Order

T001, T002, T003, T004. None can run in parallel: T003 needs the way back and extends the same test file, and
T004 describes the finished behavior. T001 and T002 alone already solve the reported fault, but they are
released only together with T003, because the way back makes a loop possible.

The Test Lab check of SC-004 isn't a task, because it needs the change in `int`. A person records it before
the release, as step 4 of [quickstart.md](quickstart.md) and the constitution (Principle XVIII) require.
