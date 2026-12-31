# Implementation Plan: An agent knows what the other teams do

**Branch**: `copilot/fix-agent-order-handling` | **Date**: 2026-12-31 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/672-know-other-teams/spec.md`

Evidence: {"track": "standard", "reason": "intentChanged, interaction, data", "required": ["spec", "ledger", "scope", "expected outcome", "requirement link", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "integrity", "transition", "tasks", "reproducer and linked fix", "failed reproduction", "passing regression", "current scope"]}

## Summary

The handover to Routing says what each other community and its agents do, cut to fixed lengths. It offers one more
choice, "not sure". Routing then chooses among the same communities. If a request to the model would be too large,
today's handover is sent instead.

Rationale: The list of handovers is worked out from the published configuration for each step, in text and in voice, so a change there reaches R16 without a new publish. Fixed lengths need one short loop and no measuring of each text.

## Technical Context

**Language and frameworks**: Python, with FastAPI and the OpenAI Agents SDK in the runtime and Reflex in Agent
Studio, in the locked versions. No new dependency.

**Storage and hosting**: no new field, table or Azure resource. One existing field gets one new meaning
([data-model.md](data-model.md)).

**Testing**: pytest for both applications, Playwright for the note, Ruff and the type checks of `ci.py check`.

**Performance**: no extra model request. In R16 the text for Routing grows from about 30 to at most 500 characters,
roughly 120 tokens for each request of an ordinary agent, and "not sure" adds about 40. The targets in
`docs/capacity.md` apply unchanged.

**Constraints**: revisions such as R16 store their own platform rules, so the text of the handover has to be enough
(FR-005).

## Constitution Check

*Checked before the research and again after the design. Both passed, without a deviation.*

| Principle | Result |
| --- | --- |
| II Security | Each handover is still checked against the published configuration. After "not sure", Routing is limited to the communities that the agent could have named. |
| III Documentation | The editor guide, the endpoint description and three runbooks change with the code. |
| V Python and Reflex | No new language, framework or blocking call. |
| VI Real-time calls | The limits of steps, time and input stay. |
| VII Monitoring | An existing event also reports that only the new text was left out. |
| IX Tests first | T001 fails before the fix. Every requirement has a test below. |
| XVI Simplicity | Fixed lengths, one constant and one helper. No new service, setting, event or stored field. |
| XVII Accessibility | Only the words of an existing note change. |
| XVIII Agent behavior | The recorded call of SC-004 checks the real model, because no evaluation suite exists. |

## Design

All paths of the runtime are below `code/backend/src/caller_runtime/`.

1. **What other communities do** (FR-001, FR-003), in `destinations` in `services/handover_rules.py`. The text for
   Routing has one line for each community that it names today, in the same order: the name, the routing
   description, then "Agents:" with the name and description of each enabled agent. An agent without a description
   has only its name. The first pair of lengths in this table that keeps the whole text within 1,000 characters is
   used for all communities. The last one is today's text, which also ends at 1,000 characters if the names are longer
   (Q12).

   | Step | Routing description | Description of each agent |
   | --- | --- | --- |
   | 1 | 200 | 100 |
   | 2 | 200 | 50 |
   | 3 | 200 | Agents left out |
   | 4 | 100 | Agents left out |
   | 5 | 50 | Agents left out |
   | 6 | Left out | Agents left out |

2. **Connected communities** (FR-001, FR-003). The handover to the entry agent of a connected community gets the same
   line from the same code, with this one community. Its routing description is therefore cut at 200 characters.
3. **"Not sure"** (FR-002). A new flag of `Destination` says that the choice is offered. `community_choices` still
   holds only communities, so the examples in `code/contracts/handover_vectors.py`, which Agent Studio checks too,
   stay as they are. `handoff_schema` puts `not sure` after the communities in the closed list. The space keeps it
   apart from every community, because no ID can have one (Q13). The description of this argument, in `handoff_schema`
   in `services/conversation_agents.py`, says: "One of the communities, in the order in which they are described.
   Choose "not sure" for a request that you can't handle if you aren't sure which of them can." It belongs there because the IDs in the list aren't the names in the text.
4. **Routing after "not sure"** (FR-002, FR-006), in `services/conversation_policy.py`. The conversation keeps its
   community while Routing is active. After `not sure`, the policy keeps this own community as the running transfer. An
   agent can never name it, so it can only mean "not sure" (Q13). From it, one helper works out the communities that
   the agent could have named; `destinations` uses the same helper. Routing may hand over only to agents of these communities, and not to
   Goodbye, as after a named community. The limit ends where that one ends (Q4). The record of the handover has no
   target community, also if it is refused, because `not sure` isn't an ID. A handover to Routing without any choice is
   still refused.
5. **A request that would be too large** (FR-004), in `_handoffs` in `services/conversation.py`. A destination with
   new text also keeps today's version, without `not sure` and without the description of the argument. The request
   is tried with the new texts first. If it doesn't fit, all destinations use today's version, and everything goes on
   as today, with the same search for the optional ones to leave out. The existing event `test.routing.offer` reports
   this with the value 0 for `agents_left_out`: only the new text was left out. `observability.py` allows this value.
6. **Agent Studio** (FR-007), in `code/management/management_app/pages/studio_inspector/instructions.py`: the words of
   the note.
7. **Documentation** (FR-007): `docs/configuration-guide.md`, `docs/conversation-endpoints.md`,
   `docs/runbooks/communities.md`, `docs/runbooks/monitoring.md` and `docs/runbooks/text-history.md`. The guide advises
   putting the topics of an agent first in its description, because other communities get only the beginning.

### Existing tests that change

- `code/backend/tests/unit/test_handover_rules.py`: the texts for Routing and connected communities get the new parts.
  The choices and the limit of 1,000 characters stay.
- `code/backend/tests/unit/test_conversation.py`: doubles that find a handover by its whole text look for the new one,
  and the tests of a request that is too large expect today's text before a handover is left out.
- `code/backend/tests/unit/test_observability.py`: 0 is a valid value of `agents_left_out`.

No check of access, isolation or history changes.

## The note in the Instructions tab

Flow: An editor opens an agent and its Instructions tab and reads the note under "Handover description". No action changes.

Layout: The same note at the same place. It says: "Read by colleagues and by agents of other communities to decide on a handover. Other communities read only the beginning." For an entry agent it goes on: "Routing and other communities also read the community's routing description."

Reading order: Label, field, limit, problems, then the note, as today.

Accessible use: The note stays the description of the field for screen readers. It is plain text without a focus stop and wraps like today.

## Risk, rollout and recovery

- **Risk**: agents may hand over more often, also when they could have answered. "Not sure" is only for requests that
  the agent can't handle. The step limit and the sentence about a request that was passed on (#659) end a loop.
- **Cost**: at most about 300 more tokens for the handover to Routing in each request of an ordinary agent, about 160
  in R16. Each connected community adds the text about its agents, within its 1,000 characters.
- **Connected communities**: an agent reads at most 200 characters of their routing description, today up to 1,000.
- **Rollout**: no migration, setting or new publish. Merging activates nothing, because `int` runs pinned image tags.
  SC-004 is recorded after the deployment ([quickstart.md](quickstart.md), step 4).
- **Recovery**: deploy the previous version. Nothing stored has to be repaired. A text conversation that waits at
  Routing after "not sure" at that moment goes back to its own community once ([data-model.md](data-model.md)).

## Checks

Checks: Each task runs its named tests and `uv run --project code/tools --locked python code/tools/scripts/ci.py check`; the whole suite is the CI check `Project checks`.

| Requirement | Proof |
| --- | --- |
| FR-001, FR-005, SC-001, SC-002 | New `code/backend/tests/integration/test_know_other_teams.py`: 4 agents without a connection between the communities, and Tech Desk also with it, text and voice |
| FR-002, FR-005, FR-006 | New `code/backend/tests/integration/test_unsure_handover.py`: the choice, the limits of Routing, a question in between, a stored conversation, a revision with its own rules, the record. `test_handover_rules.py`: when the choice is offered |
| FR-003, SC-001, SC-003 | `test_handover_rules.py`: each pair of lengths, 500 characters with R16, many communities. `code/backend/tests/load/test_handover_capacity.py`: the largest configuration |
| FR-004 | `code/backend/tests/unit/test_conversation.py` and `test_observability.py` |
| FR-007 | `code/management/tests/browser/test_studio_inspector.py` for the note; review of the five documents |
| SC-004 | Recorded call after the deployment, [quickstart.md](quickstart.md) step 4 |

## Known limits

- Tests can't prove that the real model chooses well. The recorded call covers the case of the issue, and a manual
  check covers "not sure" ([quickstart.md](quickstart.md), step 4).
- If the names alone are longer than 1,000 characters, the last communities aren't named (Q12). With the longest
  allowed names of 128 characters, 7 are named in full. With names of about 20 characters it is more than 40.
- A topic that an agent's description names only after its first 100 characters doesn't reach other communities. With
  many communities, only the descriptions of the communities or their names are left.
- An agent that isn't an entry agent now has two ways out if it isn't sure: its own entry agent (#659) and Routing.
  Both lead on, and the entry agent can choose "not sure" too.

## Project Structure

Documentation: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `quickstart.md`, `tasks.md`, `gates.md` and
`questions.md` in `specs/672-know-other-teams/`. The code stays in the two existing applications. New files are only
the two tests above.
