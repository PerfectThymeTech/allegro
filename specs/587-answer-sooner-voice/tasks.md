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
- [X] T006 [US1] Log the times of an early answer from `code/backend/src/caller_runtime/services/turn_timing.py`, step 11 of the plan (FR-012, SC-004)
  Tests first. In `unit/test_turn_timing.py` with a simulated clock: each new field of the [contract](contracts/turn-log-fields.md) with an early, a complete and a text answer; `turn_seconds` ends at the first spoken word of an early answer, and after a tool or a handover at the answer that follows; remarks, greetings and failure sentences never end it. An interruption, a failure and the end of the call, each in three states: while the agent writes, after it has finished but before a word was spoken, and after both. Only in the last one the turn is completed; in the others it has no answer, also if a tool follows the interruption. Each turn is reported once, and before the next one. In `unit/test_observability.py`: the new names and no others. In `integration/test_turn_timing.py`: a voice call with an early answer and one handover. Then change `services/conversation.py` and `observability.py`. Update turn timing in `docs/conversation-endpoints.md`, and the fields and the query in `docs/runbooks/monitoring.md`.
  Check: `<pytest> tests/unit tests/contract tests/integration` and `<check>` pass.

## Phase 3: User Story 1 and User Story 2 - Points of the independent review

**Goal**: The points that @marvinbuss decided after the review of T001 to T006 are fixed, steps
13 to 19 of the plan.

**Independent test**: The tests of each task fail before its change and pass after it.

- [X] T007 [US1] Don't end a first sentence at a full stop in front of a digit in `code/backend/src/caller_runtime/services/speech_parts.py`, step 13 of the plan (FR-003)
  Tests first, in the table of `unit/test_speech_parts.py`: "Bestellung Nr. 4711" and "ca. 3 Tage" stay together, and "!" or "?" in front of a digit still ends the sentence.
  Check: `<pytest> tests/unit/test_speech_parts.py` and `<check>` pass.
- [X] T008 [US1] Give the next step the heard sentence as an `assistant` item in `code/backend/src/caller_runtime/services/conversation.py`, step 14 of the plan (FR-002)
  Tests first, in `integration/test_early_answer.py`: after a tool, a handover and a refused handover the sentence is in an `assistant` item only, and the `developer` message has the fixed text and nothing else. Update `docs/conversation-endpoints.md`.
  Check: `<pytest> tests/integration/test_early_answer.py` and `<check>` pass.
- [X] T009 [US2] Name the community of each agent and leave out what isn't enabled in `code/backend/src/caller_runtime/services/handover_rules.py` and `services/conversation.py`, steps 15 and 16 of the plan (FR-008, FR-011)
  Tests first. In `unit/test_handover_rules.py`: two agents with the same name and description in two communities differ, the text stays within 1,000 characters with a long description, and without further agents the texts are the ones of today. In `integration/test_handover_boundaries.py`: a transfer into one community goes on although the configuration has more than 128 destinations. Update the handover tables in `docs/conversation-endpoints.md` and `docs/configuration-guide.md`.
  Check: `<pytest> tests/unit tests/integration/test_handover_paths.py tests/integration/test_handover_boundaries.py tests/load/test_handover_capacity.py` and `<check>` pass.
- [X] T010 [US1] Start no first sentence once an action was called in `code/backend/src/caller_runtime/services/conversation.py`, step 17 of the plan (FR-002, FR-006)
  Tests first, in `integration/test_early_answer.py`: text that arrives after the tool or the handover was called starts no sentence, and the next step begins with nothing left of it.
  Check: `<pytest> tests/integration/test_early_answer.py` and `<check>` pass.
- [X] T011 [US1] Let listening sounds not drop the rest in `code/backend/src/caller_runtime/services/listening_sounds.py`, step 18 of the plan (FR-006)
  Tests first. In `contract/test_listening_vectors.py` of both applications, with the new `code/contracts/listening_vectors.py`: the list, both limits and the examples are the same. In `integration/test_early_answer.py`: "Okay" and "Mm-hmm" keep the rest, "Stop", "No", "Okay, stop" in two pieces, three sounds, a sound longer than 1 s and a new request drop it. Then change `services/conversation.py` and `api/voice.py`, and `docs/conversation-endpoints.md`.
  Check: `<pytest> tests/unit tests/contract tests/integration/test_early_answer.py`, `uv run --directory code/management --no-sync python -m pytest -q tests/contract/test_listening_vectors.py` and `<check>` pass.
- [X] T012 [US1] Check that the rest of an answer is spoken in `code/backend/src/caller_runtime/services/conversation.py`, step 19 of the plan (FR-002, FR-006)
  Tests first. In `unit/test_speech_parts.py`: when the rest has begun. In `integration/test_early_answer.py`: without a sound of the caller the rest is given once; after a sound and silence it is given once more; if it stays unheard, it is recorded as not delivered and logged; words of GPT-Live, "Stop", a newer request, the goodbye and the end of the call cause no second one; nothing is given more than twice, and no sentence that was heard is given again. Update `docs/conversation-endpoints.md`, and say at `pause_seconds` in `docs/runbooks/monitoring.md` that the pause can also be a natural one.
  Check: `<pytest> tests/unit tests/contract tests/integration` and `<check>` pass.

## Phase 4: User Story 1 - Second look of the independent review (Priority: P1)

**Goal**: The rest is never said twice only because GPT-Live used fewer words, and a request that
waits starts at once.

**Independent test**: with GPT-Live's own words for an answer and an "Okay" of the caller, the
rest is given once; with a second request already waiting, that one starts without a delay.

- [X] T013 [US1] Count a new stretch of GPT-Live's words as the beginning of the rest in `code/backend/src/caller_runtime/services/conversation.py`, step 20 of the plan (FR-002)
  Tests first, in `integration/test_early_answer.py`. First the example of the review: the agent writes "Ihre Bestellung mit der Nummer 4711 hat unser Lager heute Morgen verlassen. Sie kommt morgen an.", GPT-Live says "Ihre Bestellung 4711 ist heute früh raus. Morgen ist sie bei Ihnen." with a pause between the sentences, the caller says "Okay" and waits: the rest is given once and stays in the history as given. Then: a pause that began before the rest was sent counts too, and a stretch that began before it doesn't, so a dropped rest is still given once more. Update `docs/conversation-endpoints.md`.
  Check: `<pytest> tests/unit/test_speech_parts.py tests/integration/test_early_answer.py` and `<check>` pass.
- [ ] T014 [US1] Don't watch the rest when another request already waits in `code/backend/src/caller_runtime/services/conversation.py`, step 21 of the plan (FR-006)
  Test first, in `integration/test_early_answer.py`: a second request arrives before the first sentence is written; after the rest was sent, that request starts without the time of the watch, and the rest stays in the history as given. Update `docs/conversation-endpoints.md`.
  Check: `<pytest> tests/unit tests/contract tests/integration` and `<check>` pass.
- [ ] T015 [US1] Say in `docs/runbooks/monitoring.md` that `work_seconds` includes the watch and that `turn_seconds` is the value to compare with earlier calls, step 22 of the plan (FR-012)
  Check: `<check>` passes.

## Dependencies and execution order

T001 to T006, one after the other: they share `services/conversation.py` and the
documentation. T001 comes before T002, so that no configuration can exceed the limit in
between. After T003 the direct handovers are complete and work without the rest. T004 to T006
don't need T001 to T003.

T007 to T012 come after T006, one after the other.

T013 to T015 come after T012, one after the other.

The Test Lab check and the 20 simulated calls in `int` come after the deployment, see the
[quickstart](quickstart.md). They are no task of this list, and the Test Lab result belongs in
the record of the release.
