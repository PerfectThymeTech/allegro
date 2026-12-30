# Tasks: Answer sooner in voice

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not here.
Merge `main` before T001 and build on its waits (#590). The paths of the code are below
`code/backend/src/caller_runtime/`, those of the tests below `code/backend/tests/`, unless
they start with `code/` or `docs/`. `<pytest>` is
`uv run --directory code/backend --no-sync python -m pytest -q`, and `<check>` is
`uv run --project code/tools --locked python code/tools/scripts/ci.py check`.

## Phase 1: User Story 2 - One handover to the right agent (Priority: P1)

**Goal**: Routing hands over directly to the right agent, in voice and text.

**Independent test**: Ask for the second agent of a community, and count the handovers.

- [X] T001 [US2] Leave out optional handovers that don't fit into a model request, in `code/backend/src/caller_runtime/services/conversation.py`, step 3 of the plan (FR-011)
  Tests first. In `unit/test_conversation.py`, with optional destinations made by hand: a request at exactly `max_input_tokens` keeps all, and one byte more leaves out the last optional one; a long conversation and long instructions leave out more; Goodbye and the first agents always stay, and without any optional one the request is byte for byte the one of today, also if more than 100 were left out; the event comes once and again only when the number changes. In `unit/test_observability.py`: the event allows only the fields of the [contract](contracts/turn-log-fields.md) and no names. What fits here also passes the check of the adapter. Then add `optional` as defined by `Destination.optional` in [data-model.md](data-model.md) to `services/handover_rules.py`, share the size function with `adapters/foundry_text.py`, pass the limit in `composition.py` and allow the event in `observability.py`. No published configuration behaves differently yet. Add the event to `docs/runbooks/monitoring.md`.
  Check: `<pytest> tests/unit tests/contract tests/integration/test_handover_paths.py` and `<check>` pass.
- [X] T002 [US2] Offer Routing every enabled agent of its communities in `code/backend/src/caller_runtime/services/handover_rules.py`, steps 1, 2 and 4 of the plan (FR-008 to FR-011, FR-013, SC-002, SC-005)
  Tests first. In `integration/test_handover_paths.py`: a question for the second agent reaches it with one handover, in voice and text; this fails before the change. In `unit/test_handover_rules.py` and `unit/test_community_visibility.py`: today's destinations keep their order and names and the further ones follow, agents without a link are offered, disabled agents and communities and those without a link from Routing aren't, a transfer to one community offers only its agents, an agent without a description shows its name, the sentence for the first agent is there only if the step offers others of its community, and survives the cut to 1,000 characters, and the lists of all other agents are unchanged. In `integration/test_handover_boundaries.py`: a handover to an agent that was left out or isn't allowed is handled by the published configuration. In `load/test_handover_capacity.py`: 200 agents in 50 communities. Change `domain/visibility.py` and `code/contracts/handover_vectors.py`, and compare by community in `code/management/tests/unit/test_handover_rows.py`. Update the handover rules in `docs/conversation-endpoints.md`, `docs/runbooks/communities.md`, `docs/capacity.md` and the communities in `docs/configuration-guide.md`.
  Check: `<pytest> tests/unit tests/contract tests/integration tests/load/test_handover_capacity.py`, `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_handover_rows.py` and `<check>` pass.
- [X] T003 [US2] Tell editors about the reach of Routing in `code/management/management_app/pages/studio_inspector/handovers.py`, step 5 of the plan (FR-014)
  Tests first, in `code/management/tests/browser/test_studio_inspector.py`: the sentence stands above the first community for Routing and for no other agent, has no focus stop, and doesn't overflow at 320 px. Then add it. Add the notice for editors to *Handovers* and the sentence to the Handovers tab in `docs/configuration-guide.md`, and change `docs/management-frontend.md` where it names the old rule. The notice says that every enabled agent of a listed community can be reached, also without a link, that disabling an agent keeps it away, and that in a very large configuration an agent without a link may be left out.
  Check: `uv run --project code/tools --locked python code/tools/scripts/ci.py frontend`, then `uv run --directory code/management --no-sync python -m pytest -q tests/browser/test_studio_inspector.py` and `<check>` pass.

## Phase 2: User Story 1 - The first sentence comes at once (Priority: P1)

**Goal**: The voice speaks the first sentence while the agent writes the rest.

**Independent test**: Let an agent write a slow answer, and check when the voice gets which
text.

- [X] T004 [US1] Find the first sentence in `code/backend/src/caller_runtime/services/speech_parts.py`, step 6 of the plan (FR-003, FR-004)
  Tests first, in `unit/test_speech_parts.py`, one table: nothing before the next sentence begins; first sentences of four and five words; two short sentences go together; all sentence ends with closing quotes and brackets; "3. Januar", "z. B.", a lower-case next letter, a line break and a list; text that arrives letter by letter gives the same result. The first sentence and the rest together are always the exact text. The function isn't used yet.
  Check: `<pytest> tests/unit/test_speech_parts.py` and `<check>` pass.
- [X] T005 [US1] Speak the first sentence while the agent writes in `code/backend/src/caller_runtime/services/conversation.py`, steps 7 to 10 of the plan (FR-001 to FR-007, FR-013, SC-001, SC-003)
  Tests first, in the new `integration/test_early_answer.py`. With a slow answer, the voice gets the first sentence before the last one is written; this fails before the change. One table for the ways out, each before the sentence is sent, while it is being written to the voice, after it is sent and after it is heard: complete answer, tool, handover, interruption, new request, failure, time limit, Goodbye and end of the call. Expect for each what the voice got, that no sentence was given to it twice, the entries of the history, and that no task is left. A sentence that is withdrawn causes no wait for its first word and no second attempt. After a tool or a handover, the next step gets the line about the heard sentence, and a new wait begins. A lost first sentence is sent once more, and then the whole answer counts as not delivered. A remark that waits, of this or another request, doesn't come after the first sentence. Both notes stay out of the history and the log. A text conversation gets the same messages as before. Then change `services/conversation.py`, with the notes next to today's note. Update speaking and waits in `docs/conversation-endpoints.md`.
  Check: `<pytest> tests/unit tests/contract tests/integration` and `<check>` pass.
- [ ] T006 [US1] Log the times of an early answer from `code/backend/src/caller_runtime/services/turn_timing.py`, step 11 of the plan (FR-012, SC-004)
  Tests first. In `unit/test_turn_timing.py` with a simulated clock: each new field of the [contract](contracts/turn-log-fields.md) with an early, a complete and a text answer; `turn_seconds` ends at the first spoken word of an early answer, and after a tool or a handover at the answer that follows; remarks, greetings and failure sentences never end it. An interruption, a failure and the end of the call, each in three states: while the agent writes, after it has finished but before a word was spoken, and after both. Only in the last one the turn is completed; in the others it has no answer, also if a tool follows the interruption. Each turn is reported once, and before the next one. In `unit/test_observability.py`: the new names and no others. In `integration/test_turn_timing.py`: a voice call with an early answer and one handover. Then change `services/conversation.py` and `observability.py`. Update turn timing in `docs/conversation-endpoints.md`, and the fields and the query in `docs/runbooks/monitoring.md`.
  Check: `<pytest> tests/unit tests/contract tests/integration` and `<check>` pass.

## Dependencies and execution order

T001 to T006, one after the other: they share `services/conversation.py` and the
documentation. T001 comes before T002, so that no configuration can exceed the limit in
between. After T003 the direct handovers are complete and work without the rest. T004 to T006
don't need T001 to T003.

The Test Lab check and the 20 simulated calls in `int` come after the deployment, see the
[quickstart](quickstart.md). They are no task of this list, and the Test Lab result belongs in
the record of the release.
