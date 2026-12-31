# Implementation Plan: An agent can return to its own team

**Branch**: `copilot/fix-agent-return-to-team-issue` | **Date**: 2026-12-31 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/659-return-to-own-team/spec.md`

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, access", "required": ["spec", "ledger", "scope", "expected outcome", "requirement link", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "impact", "rollout", "success and failure checks", "recovery", "tasks", "reproducer and linked fix", "failed reproduction", "passing regression", "current scope"]}

## Summary

The runtime offers every ordinary agent the entry agent of its own community. An agent that gets a request
which another agent already had is told not to hand it back in vain. Before the steps of a request run out,
the agent that has it can only answer. The Handovers tab shows the way back.

Rationale: The list of handovers is the one place that both the offer and the check of a handover use, so one new entry there works in text, in voice and in revisions that are already published. The other changes only keep the loop that this makes possible from ending in an error.

## Technical Context

**Language and frameworks**: Python, with FastAPI and the OpenAI Agents SDK in the runtime and Reflex in Agent
Studio, in the locked versions. No new dependency, because the change extends existing rules.

**Storage and hosting**: unchanged. Nothing is stored, and no Azure resource changes.

**Testing**: pytest for both applications, Playwright for the Handovers tab, Ruff and the type checks of `ci.py check`.

**Performance**: no extra model request without a handover. One more handover in the list and at most a short
text per step. The limits stay 8 steps, 20 s in text and 30 s in voice, and the targets in `docs/capacity.md`
apply unchanged.

**Constraints**: revisions such as R16 store their own platform rules, so a change to the shipped rules
wouldn't reach them ([research.md](research.md), R3).

## Constitution Check

*Checked before the research and again after the design. Both passed, without a deviation.*

| Principle | Result |
| --- | --- |
| II Security | A handover is still checked against the published configuration. Agents keep only their own tools. The new text is fixed and names no agent. |
| III Documentation | The editor guide, the endpoint description, the console description and two runbooks change with the code. |
| V Python and Reflex | No new language, framework or blocking call. |
| VI Real-time calls | The limits stay. A loop ends inside them, now with an answer. |
| VII Monitoring | Existing events. The runbook describes how a loop looks now. |
| IX Tests first | T001 fails before the fix. Every requirement has a test below. |
| X Specification | Enhanced track, because callers reach more agents and their tools. Threats, failures and cost are under *Risk, rollout and recovery*. The review of the access is deferred until before the image tags of `int` change (Q4). |
| XVI Simplicity | One new entry in an existing list, one mark per request and one condition for the last step. No rule about the time, and no new service, setting or event. |
| XVII Accessibility | The existing locked row is reused, and the browser test checks it. |
| XVIII Agent behavior | A Test Lab check in text and voice is recorded before release (SC-004), because no evaluation suite exists. |

## Design

All paths of the runtime are below `code/backend/src/caller_runtime/`.

1. **The way back** (FR-001 to FR-003, FR-006, FR-009), in `destinations` in `services/handover_rules.py`.
   An ordinary agent gets the usable entry agent of its own community as a `peer`, unless it is that agent or
   an arrow already leads there. The check when a handover is applied uses the same list. It comes after the
   sorted list and has the existing mark `optional`, like the further agents of Routing (#587). So today's
   handovers keep their names, and `_handoffs` leaves the way back out, with its sentence, if the request to the
   model would be too large. The existing event `test.routing.offer` logs that. It is sent only when the number
   of agents left out changes, so this number is now remembered per agent. Otherwise one that Routing left out
   just before would hide it.
2. **What the entry agent is for** (FR-001, FR-004). Its description at the agents of its own community ends
   with one sentence: it also takes requests that the agent can't handle and that fit no other handover. It is
   added with and without an arrow, so that an arrow doesn't make the way back worse. The whole text stays
   within 1,000 characters, and the sentence is never cut.
3. **A request that was passed on** (FR-005), in `services/delegation.py` and `services/conversation.py`. A
   request remembers whether an ordinary agent handed it over. From then on each step gets one fixed sentence
   after the instructions: "Another agent already had this request and passed it on: don't hand the same part
   of it back, and if no other agent clearly fits, say what you can't do and what you can." Another part may
   still go back. A handover from Welcome or Routing alone doesn't count, because they only pass on. The
   sentence is added while the request runs, so it reaches R16. It counts toward the size of the request to
   the model.
4. **The last step is an answer** (FR-010), in `_execute`, `_tools` and `_handoffs` in `services/conversation.py`.
   The rules are in [data-model.md](data-model.md). At step 7 or 8 no handover is offered, because the next
   agent would have no step left to answer. If the request was handed on before, tools are left out too, for
   the same reason. Instead of the sentence of step 3, the agent is then told to answer now and to say what it
   can't do and what it can. If Routing gives this answer, a transfer that isn't finished ends with it. There
   is no rule about the time.
5. **The Handovers tab** (FR-007), in `code/management/management_app/services/handover_rows.py`. A new row
   without an item to remove, as the visual decision describes. The existing tab shows such a row as locked.
   The shared examples in `code/contracts/handover_vectors.py` compare both sides.
6. **Documentation** (FR-008): `docs/configuration-guide.md`, `docs/conversation-endpoints.md`,
   `docs/management-frontend.md`, `docs/runbooks/communities.md` and `docs/runbooks/monitoring.md`.

### Existing tests that change

`test_a_handover_past_the_step_limit_is_refused_and_recorded` expects that a loop ends with an error. FR-010
asks for the opposite, so the test then expects an answer, no error and a next request that is answered.
The refusal at the limit stays in the code as a safety net and gets a unit test.

Three tests compare exact texts and get the new ones (Q8). Their checks of history, access and isolation stay:

- `test_descriptions_are_the_agent_description_or_name_cut_to_1000_characters` in `test_handover_rules.py`
- `test_text_executor_applies_an_sdk_handoff_and_the_destination_sees_everything` in `test_conversation.py`
- `test_a3_after_a_transfer_through_routing_billing_sees_the_earlier_billing_exchange` in `test_conversation.py`

`test_a_voice_test_shows_the_agent_and_the_tool_only_in_the_console` in `test_conversation.py` answers in step 7.
Its model double looks for a tool before it answers, and no tool is offered there any more. So the double answers
without looking. What the test checks stays.

## The Handovers tab

Flow: An editor opens an agent and its Handovers tab. The way back is there without any action. Adding an arrow to the entry agent replaces the locked row with one that can be removed; removing the arrow brings the locked row back.

Layout: One row in the existing list, sorted by name with the colleagues, above connected communities, Routing and Goodbye. It has the agent symbol, the name, the reason "Entry agent of this community" and "can't be removed", and the Locked mark. If callers don't get it, it says why, for example that the agent is disabled.

Reading order: Name, reason, state, then the Locked mark, as in the existing locked rows. The order on the page is the order for the keyboard and for screen readers.

Accessible use: The row is a list item with text for its reason and its lock, never colour alone. It adds no focus stop, because there is nothing to operate. It wraps at 320 px like the other rows.

## Risk, rollout and recovery

Impact: Callers reach entry agents, and so their tools, where an editor drew no arrow. This applies to all published configurations at once. An editor who left out an arrow to keep an agent from the entry agent must now disable the entry agent, and the notice in the guide says so. A request that is passed on can take longer than a wrong refusal today, but never longer than the present limits.

Threats and failures: A caller can talk an agent into a handover to the entry agent. That agent still has only its own tools, and each handover and tool call is checked as today. Two agents can pass a request on in vain; the fixed sentence and the step limit end that. If the way back is left out of a very large request, the agent answers without it, as today.

Cost: Each request of an ordinary agent without an arrow to its entry agent grows by one handover, with at most 1,000 characters of description. A request that is passed on takes more model steps than a wrong refusal, at most the 8 steps of today.

Rollout: No migration, setting or new publish. The runtime and Agent Studio ship in the same release; while only one of them is updated, the tab can differ from the calls for a short time. Merging activates nothing, because `int` runs pinned image tags. Before these tags change, a review agent without a part in the design or the code reviews the access in the finished code, and the result goes into #273. The review by people before anybody else gets access is tracked in #297. Before the release, the conversation of the issue is repeated in Test Lab in text and voice in `int`, and the result is recorded in the pull request or the release record.

Success and failure checks: The Test Lab check succeeds if Billing Desk answers the invoice question in both modes and the caller isn't sent elsewhere. After the release, watch refused handovers and the time to the answer. A loop shows as several applied handovers of one request, no longer as a refusal at the step limit.

Recovery: Deploy the previous version. Nothing stored has to be repaired, and conversations in progress stay readable, because the handovers in their history use an existing kind.

## Checks

Checks: Each task runs its named tests and `uv run --project code/tools --locked python code/tools/scripts/ci.py check`; the whole suite is the CI check `Project checks`.

| Requirement | Proof |
| --- | --- |
| FR-001, SC-001 | New `code/backend/tests/integration/test_handover_return.py`: Billing and Tech, text and voice, without an arrow back |
| FR-002, FR-003, FR-009 | `code/backend/tests/unit/test_handover_rules.py`: once with an arrow, not for itself, not if disabled, missing or elsewhere, in a community that isn't routable, other rows unchanged. `code/backend/tests/unit/test_conversation.py`: left out only when the request would be too large, and logged |
| FR-004, FR-006 | `test_handover_return.py`: the entry agent answers or hands on along its arrows, and the handover is recorded |
| FR-005, FR-010, SC-002 | `test_handover_return.py` and `test_handover_boundaries.py`: the sentence in each step, the loop at the step limit, the end of a transfer, and the next request |
| FR-007, SC-003 | `code/contracts/handover_vectors.py` in both applications, `code/management/tests/unit/test_handover_rows.py` and `code/management/tests/browser/test_studio_inspector.py` |
| FR-008 | Review of the five documents |
| SC-004 | Test Lab check before release, [quickstart.md](quickstart.md) step 4 |

## Known limits

- Whether the real model chooses the way back, and follows the text about handing back, can't be proven by
  tests. The Test Lab check covers the case of the issue.
- If the model or a tool is so slow that the time runs out before the step limit, also in a loop, the caller
  gets today's message.
- In a very large request the way back can be missing. The two fixed sentences, together less than 400
  characters, are not left out: the one about a request that was passed on, and the one at an arrow to the
  entry agent. A request that is closer than that to the limit can fail, with today's message.
- The history shows an agent that a request was handed over, but not by whom. So the model decides from the
  descriptions whether a handover would send the request back.
- An agent that gets the request at step 7 can't use its tools for this request, and says so. Today the same case ends with an error.
- The runtime counts no new event for an answer at the limit.

## Project Structure

Documentation: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `quickstart.md`, `tasks.md`, `gates.md`
and `questions.md` in `specs/659-return-to-own-team/`. The code stays in the two existing applications and
the shared examples, at the paths named above.
