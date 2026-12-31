# Tasks: An agent knows what the other teams do

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [research.md](research.md)

Run the commands from the repository root. Record observed results with `gates.py log`, not here.
`<pytest>` is `uv run --directory code/backend --no-sync python -m pytest -q`, and `<ci>` is
`uv run --project code/tools --locked python code/tools/scripts/ci.py`. The quick check `<ci> check` and the
whole suite `Project checks` are named in `.github/copilot-instructions.md`.

## Phase 1: User Story 1 - Change to a topic of another team (P1), and User Story 3 - Large configurations keep working (P2)

**Goal**: An agent is told what the other communities and their agents do, and no request gets too large because of it.
Both stories are in one task, because the new text must never cost a handover.

**Independent test**: Step 1 of [quickstart.md](quickstart.md), without `test_unsure_handover.py`.

- [X] T001 [US1] Reproduce the missing knowledge, `specs/007-shared-conversation-history/contracts/handover.md#shipped-handover-rules`, with the new test `code/backend/tests/integration/test_know_other_teams.py::test_an_agent_is_told_what_the_other_community_does`; expected failure: the handover to Routing holds only the name of the other community; fix task T002
  - The test uses the communities and arrows of R16, without the connection from Billing to Technical Support that the graph of the #659 tests has. The descriptions of Billing and Order Status mention orders and deliveries, those of the technical community broken devices and repairs. Cases, in text and voice: each of the 4 agents, and Tech Desk once more with the connection. It reads what the model gets while this agent is active, and expects the routing description of the other community and the names and descriptions of its agents.
  - Check: `<pytest> tests/integration/test_know_other_teams.py` fails in all 10 cases, only because the descriptions are missing. `<ci> check` passes.
- [X] T002 [US1] [US3] Fix `specs/007-shared-conversation-history/contracts/handover.md#shipped-handover-rules` with the text about other communities in `code/backend/src/caller_runtime/services/handover_rules.py`, and rerun `code/backend/tests/integration/test_know_other_teams.py::test_an_agent_is_told_what_the_other_community_does` (FR-001, FR-003 to FR-006, SC-001 to SC-003; design steps 1, 2 and 5)
  - Tests first. `code/backend/tests/unit/test_handover_rules.py`: each pair of lengths of design step 1, with the order and names of today and at most 1,000 characters; at most 500 characters with the communities of R16 and descriptions that are longer than the cut; disabled agents, and communities that can't be reached, aren't mentioned; a connected community that isn't routable keeps its handover, with the new text; an agent without a description has only its name. A connected community gets the same text as one that Routing can reach, also with a routing description of 1,000 characters. If the names alone are longer than 1,000 characters, the text is today's and ends there, and every community can still be chosen.
  - `code/backend/tests/unit/test_conversation.py`: a request that is too large only because of the new text gets today's handovers, and none is left out. A larger one then leaves out optional handovers as today. The event has the value 0 in the first case and the number of agents in the second, and is sent again only after a change. Routing's own offer and its event stay as they are.
  - `code/backend/tests/unit/test_observability.py`: 0 is allowed for `agents_left_out`, and negative values are still refused. `code/backend/tests/load/test_handover_capacity.py`: the largest configuration keeps every handover of today and the limit of the text.
  - Then change `handover_rules.py`, `_handoffs` in `code/backend/src/caller_runtime/services/conversation.py` and the allowed range in `code/backend/src/caller_runtime/observability.py`. Change other existing tests only where the plan names them.
  - Check: `<pytest> tests/unit tests/contract tests/integration tests/load/test_handover_capacity.py` and `<ci> check` pass.

## Phase 2: User Story 2 - An agent that isn't sure (P1)

**Goal**: An agent that can't handle a request and isn't sure who can hands over to Routing without guessing.

**Independent test**: `test_unsure_handover.py` in step 1 of [quickstart.md](quickstart.md).

- [X] T003 [US2] Offer "not sure" and limit Routing to the communities that the agent could have named, in `code/backend/src/caller_runtime/services/handover_rules.py`, `code/backend/src/caller_runtime/services/conversation_agents.py` and `code/backend/src/caller_runtime/services/conversation_policy.py` (FR-002, FR-004 to FR-006; design steps 3 to 5, `pendingDestination` in [data-model.md](data-model.md))
  - Tests first, in the new file `code/backend/tests/integration/test_unsure_handover.py`, in text and voice: an agent chooses `not sure`, Routing hands over to an agent of another community, and that agent answers. Routing can't reach the own community, a connected one or Goodbye meanwhile. The limit holds after a question of Routing to the caller, and ends when Routing hands over or has to answer in the last step. The record has no target community, also if the handover is refused. A handover to Routing without any choice is still refused. A revision with its own platform rules offers the same.
  - The same file: a stored text conversation has its own community as `pendingDestination` after `not sure`, and goes on with the same limits, also with a later revision. The value is ignored if Routing isn't active or no community is left that the agent could have named. Two agents that are never sure end at the step limit with an answer and without an error.
  - `code/backend/tests/unit/test_handover_rules.py`: `not sure` is the last value of the argument, and is missing for all other handovers. No community can have it as its ID, also not `not_sure`, which stays a normal community. The argument has the description of design step 3. The examples in `code/contracts/handover_vectors.py` pass unchanged.
  - `code/backend/tests/unit/test_conversation.py`: a request that is too large gets today's handover, without `not sure` and without the description of the argument.
  - Check: `<pytest> tests/unit tests/contract tests/integration tests/load/test_handover_capacity.py` and `<ci> check` pass.

## Phase 3: Agent Studio and documentation

- [X] T004 [US1] Say who reads an agent's description, in `code/management/management_app/pages/studio_inspector/instructions.py`, `docs/configuration-guide.md`, `docs/conversation-endpoints.md`, `docs/runbooks/communities.md`, `docs/runbooks/monitoring.md` and `docs/runbooks/text-history.md` (FR-007; design steps 6 and 7)
  - Test first, in `code/management/tests/browser/test_studio_inspector.py`: the note of an entry agent and of another agent, with the words of the plan.
  - The guide: who reads the description, and that its topics belong at the beginning. The endpoint description: the texts and choices for Routing and connected communities, "not sure" and its limits, and what is left out first. The runbooks: what an agent is told about other communities, the value 0 of `agents_left_out`, and what the own community in `pendingDestination` means.
  - Check: run `<ci> frontend` once, then the changed test. `<ci> check` and `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` pass. A read of the five documents finds no sentence that says that an agent learns only the names of other communities.

## Order

T001, T002, T003, T004. None can run in parallel: T003 changes the same handover as T002, and T004 describes the
finished behavior.

The recorded call of SC-004 and the manual check of an unsure agent aren't tasks, because they need the change in
`int`. A person does both in the next recorded round after the deployment, as step 4 of [quickstart.md](quickstart.md).
