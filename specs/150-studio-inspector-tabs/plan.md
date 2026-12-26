# Implementation Plan: Console v2 · Agent Studio inspector

**Branch**: `copilot/feature-inspector-header-tabs-history` | **Date**: 2026-12-26 | [Spec #150](spec.md)

## Summary

Replace the one long form in the v2 Studio inspector with a header, tabs and a
last published line, for agents and communities. One new read-only endpoint
lists the published revisions that changed an agent. Every edit uses today's
actions and rules, and today's page keeps its form. See
[decisions](research.md), [data](data-model.md) and the
[contract](contracts/agent-history.md).

Evidence: {"track":"high-risk","reason":"intentChanged, interaction, interface, access, privacy","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","impact","rollout","success and failure checks","recovery","tasks","current scope"]}

## Technical Context

Existing Python 3.15, FastAPI and Reflex management application on the existing
Azure Container Apps host, reading the existing Cosmos container. No new
service, dependency, setting, query, index or stored field.

Rationale: Each revision already records who last changed every agent, the
revision listing exists, and the editor already has every action and rule. So
the feature adds one endpoint that follows those records and rearranges
existing controls. A separate history store, comparing whole revisions and a
second set of editing rules were rejected: each adds something to maintain or
can disagree with the published record.

## Design

Flow: Select an agent → read its header → use the switch, or open a tab and edit
→ save or publish as today. **History** → **Show older** until the revision that
created the agent. Selecting another agent keeps the open tab.

Layout: Top to bottom as pictured in the issue: name and role with the switch
and **Delete** at the right, labels, tab bar, the open tab and, for agents, the last published line.
Only the open tab scrolls, also in the narrow drawer.

Reading order: Name and role, switch, **Delete**, labels, tabs, the open tab, last
published line.

Accessible use: The shared switch and tabs with their keyboard support and
visible focus. Labels and states are words, not only colour. A disabled switch
has its reason as its description. Closed tabs are hidden from the keyboard and
screen readers. Loading is a status and failure an alert. **Show older** moves
focus to the first new row.

Impact: Editors see, per agent, revision numbers, dates and publishers' names
that the Releases page already shows them. No other role gains access. The
answer holds no prompt text or account ID and nothing is written. The main threat
is a caller without the editor role reading publishers' names: the server checks the
role before any read, and refusals are audited.
Ten rows cost about ten small queries, started when an editor selects an agent.

Rollout: Off in every environment, because v2 is. Before v2 is first switched on
anywhere, the independent privacy and security review tracked in #297 must also
cover this endpoint.

Success and failure checks: Editors see exactly the revisions that changed the
agent; other callers get no data; the legacy shell has no endpoint. A failed
read shows **Retry** and leaves the other tabs working.

Recovery: Leave v2 unselected or revert the change. No data needs restoring.

1. `api/agent_history.py`: the endpoint and the walk through the records, mounted
   beside the Releases endpoints in `composition.py`, for v2 only.
2. `pages/studio_inspector/`: `__init__.py` holds the header, tab bar and last
   published line. `instructions.py`, `handovers.py`, `tools.py` and `history.py`
   hold one agent tab each, and `community.py` the two community tabs. Each tab is
   one function, so #163, #164 and #165 replace one file each. Existing row and
   form functions are reused; `agent_row` and `community_row` stay for today's page.
3. `state/agent_history.py`: loads the history for the selected agent, again after
   a publication, and drops an answer for an earlier selection. `state/inspector.py`:
   the open tabs, the header's text and the changed label.
4. Shared edits, each as small as possible: `pages/studio.py` calls the new inspector
   instead of `settings_panel()` and lets only the tab scroll. `ConfigurationEditorState`
   keeps a copy of the loaded graph. The shared `tabs()` gets an optional argument
   that keeps closed tabs mounted, so that typed text and choices survive.
5. `docs/management-frontend.md` and `docs/configuration-guide.md`: text only.

#351 (issue #151) changes the neighbouring lines of `pages/studio.py` and is
expected to merge first. `main` is merged before each session ends. The **Add an
agent** form is left out of Settings if #351 is merged by then, and kept otherwise.

Checks: contract tests for the listed revisions, paging and access; browser tests
for the switch and for input that survives a tab change; one keyboard journey in
both themes and the narrow drawer; the existing Studio and legacy page tests;
`ci.py check` and CI. See [quickstart](quickstart.md).

## Constitution Check

Before and after design: one disabled increment exception (X), which needs the
approver's explicit consent. The independent privacy and security review of the
history endpoint would be deferred until before v2 is first switched on, with
the Releases review that #297 tracks.

Proof that it stays off: existing tests show that no checked-in environment selects v2
and that missing or invalid settings, upgrades and rollback keep the legacy shell. T003
extends the test that the legacy shell has no history endpoint. After approval, the
ledger records the exception, its owner (@marvinbuss) and this proof.

The endpoint uses the existing sign-in, session boundary, service identity and
denial audit (I, II, IV, V), and logs no content (VII). No infrastructure change
(VIII). Tests come first (IX), docs change with the code (III), and the inspector
meets WCAG 2.2 AA (XVII). A person approves before code (XI). No shared harness
file changes (XIII). Merging activates nothing.
