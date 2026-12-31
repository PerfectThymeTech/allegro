# Implementation Plan: An agent can return to its own team

**Branch**: `copilot/fix-agent-return-to-team-issue` | **Date**: 2026-12-31 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/659-return-to-own-team/spec.md`

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, access", "required": ["spec", "ledger", "scope", "expected outcome", "requirement link", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "impact", "rollout", "success and failure checks", "recovery", "tasks", "reproducer and linked fix", "failed reproduction", "passing regression", "current scope"]}

## Summary

The runtime offers every ordinary agent the entry agent of its own community. An agent that gets a request
which another agent already had is told not to hand it back in vain. Before the steps of a request run out,
or its time in a loop, the agent that has it can only answer. The Handovers tab shows the way back.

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
| II Security | A handover is still checked against the published configuration. Agents keep only their own tools. Names in the new text come only from the published configuration. |
| III Documentation | The editor guide, the endpoint description, the console description and two runbooks change with the code. |
| V Python and Reflex | No new language, framework or blocking call. |
| VI Real-time calls | The limits stay. A loop ends inside them, now with an answer. |
| VII Monitoring | Existing events. The runbook describes how a loop looks now. |
| IX Tests first | T001 fails before the fix. Every requirement has a test below. |
| XVI Simplicity | One new entry in an existing list, one list per request and one condition. No new service, setting or event. |
| XVII Accessibility | The existing locked row is reused, and the browser test checks it. |
| XVIII Agent behavior | A Test Lab check in text and voice is recorded before release (SC-004), because no evaluation suite exists. |

## Design

All paths of the runtime are below `code/backend/src/caller_runtime/`.

1. **The way back** (FR-001 to FR-003, FR-006, FR-009), in `destinations` in `services/handover_rules.py`.
   An ordinary agent gets the usable entry agent of its own community as a `peer`, unless it is that agent or
   an arrow already leads there. The check when a handover is applied uses the same list. The names
   `handover_<n>` follow the sorted list, so later numbers can move by one. They are valid for one step only.
2. **What the entry agent is for** (FR-001, FR-004). Its description at the agents of its own community ends
   with one sentence: it also takes requests that the agent can't handle and that fit no other handover. It is
   added with and without an arrow, so that an arrow doesn't make the way back worse. The whole text stays
   within 1,000 characters, and the sentence is never cut.
3. **Who already had the request** (FR-005), in `services/delegation.py` and `services/conversation.py`. A
   request remembers the ordinary agents that had it. The next agent gets a short text after its
   instructions: the names of the others that had it, not to hand the same part back to one that couldn't
   help, and otherwise to say what it can't do and what it can. Another part may still go back. Routing and
   Welcome aren't named, because they only pass on. The text is added in each step, so it reaches R16. It
   counts toward the size of the request to the model.
4. **The last step is an answer** (FR-010), in `_execute`, `_tools` and `_handoffs` in `services/conversation.py`.
   The rules are in [data-model.md](data-model.md). At step 7 or 8 no handover is offered, because the next
   agent would have no step left to answer. If the request was handed on before, tools are left out too, for
   the same reason. In a loop the same applies when at most 40 % of the time is left: 8 s in text, 12 s in
   voice. The agent is then told to answer now and to say what it can't do and what it can.
5. **The Handovers tab** (FR-007), in `code/management/management_app/services/handover_rows.py`. A new row
   without an item to remove, as the visual decision describes. The existing tab shows such a row as locked.
   The shared examples in `code/contracts/handover_vectors.py` compare both sides.
6. **Documentation** (FR-008): `docs/configuration-guide.md`, `docs/conversation-endpoints.md`,
   `docs/management-frontend.md`, `docs/runbooks/communities.md` and `docs/runbooks/monitoring.md`.

### An existing test that changes

`test_a_handover_past_the_step_limit_is_refused_and_recorded` expects that a loop ends with an error. FR-010
asks for the opposite, so the test then expects an answer, no error and a next request that is answered.
The refusal at the limit stays in the code as a safety net and keeps its unit test.

## The Handovers tab

Flow: An editor opens an agent and its Handovers tab. The way back is there without any action. Adding an arrow to the entry agent replaces the locked row with one that can be removed; removing the arrow brings the locked row back.

Layout: One row in the existing list, sorted by name with the colleagues, above connected communities, Routing and Goodbye. It has the agent symbol, the name, the reason "Entry agent of this community" and "can't be removed", and the Locked mark. If callers don't get it, it says why, for example that the agent is disabled.

Reading order: Name, reason, state, then the Locked mark, as in the existing locked rows. The order on the page is the order for the keyboard and for screen readers.

Accessible use: The row is a list item with text for its reason and its lock, never colour alone. It adds no focus stop, because there is nothing to operate. It wraps at 320 px like the other rows.

## Risk, rollout and recovery

Impact: Callers reach entry agents, and so their tools, where an editor drew no arrow. This applies to all published configurations at once. An editor who left out an arrow to keep an agent from the entry agent must now disable the entry agent, and the notice in the guide says so. A request that is passed on can take longer than a wrong refusal today, but never longer than the present limits.

Rollout: No migration, setting or new publish. The runtime and Agent Studio ship in the same release; while only one of them is updated, the tab can differ from the calls for a short time. Before the release, the conversation of the issue is repeated in Test Lab in text and voice in `int`, and the result is recorded in the pull request or the release record.

Success and failure checks: The Test Lab check succeeds if Billing Desk answers the invoice question in both modes and the caller isn't sent elsewhere. After the release, watch refused handovers and the time to the answer. A loop shows as several applied handovers of one request, no longer as a refusal at the step limit.

Recovery: Deploy the previous version. Nothing stored has to be repaired, and conversations in progress stay readable, because the handovers in their history use an existing kind.

## Checks

Checks: Each task runs its named tests and `uv run --project code/tools --locked python code/tools/scripts/ci.py check`; the whole suite is the CI check `Project checks`.

| Requirement | Proof |
| --- | --- |
| FR-001, SC-001 | New `code/backend/tests/integration/test_handover_return.py`: Billing and Tech, text and voice, without an arrow back |
| FR-002, FR-003, FR-009 | `code/backend/tests/unit/test_handover_rules.py`: once with an arrow, not for itself, not if disabled, missing or elsewhere, in a community that isn't routable, other rows unchanged |
| FR-004, FR-006 | `test_handover_return.py`: the entry agent answers or hands on along its arrows, and the handover is recorded |
| FR-005, FR-010, SC-002 | `test_handover_return.py` and `test_handover_boundaries.py`: the text of each step, the loop at the step limit and at the time limit, and the next request |
| FR-007, SC-003 | `code/contracts/handover_vectors.py` in both applications, `code/management/tests/unit/test_handover_rows.py` and `code/management/tests/browser/test_studio_inspector.py` |
| FR-008 | Review of the five documents |
| SC-004 | Test Lab check before release, [quickstart.md](quickstart.md) step 4 |

## Known limits

- Whether the real model chooses the way back, and follows the text about handing back, can't be proven by
  tests. The Test Lab check covers the case of the issue.
- If the model or a tool fails, or the model doesn't answer in the time kept for it, the caller still gets
  today's message. A handover that starts just before the last 40 % leaves about 1 s at the slowest value measured so far.
- An agent that gets the request at step 7 can't use its tools for this request, and says so. Today the same case ends with an error.
- The runtime counts no new event for an answer at the limit.

## Project Structure

Documentation: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `quickstart.md`, `tasks.md`, `gates.md`
and `questions.md` in `specs/659-return-to-own-team/`. The code stays in the two existing applications and
the shared examples, at the paths named above.
