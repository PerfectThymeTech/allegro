# Implementation Plan: Console v2 · Agent Studio Tools tab

**Branch**: `copilot/feature-console-v2-tools-tab` | **Date**: 2026-12-26 | [Spec #165](spec.md)

## Summary

Replace the Tools tab of the v2 inspector with one row per tool and its state, and
move today's Tools section into a dialog. One new read-only endpoint says which
tools the permission record blocks. Every edit uses today's rules, and today's
page keeps its section. See [decisions](research.md), [data](data-model.md) and
the [contract](contracts/blocked-tools.md).

Evidence: {"track":"high-risk","reason":"intentChanged, interaction, interface, access, security","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","impact","rollout","success and failure checks","recovery","tasks","current scope"]}

## Technical Context

Existing Python 3.15, FastAPI and Reflex management application on the existing
Azure Container Apps host, reading the existing Cosmos document. No new service,
dependency, setting, query, index or stored field.

Rationale: The permission record, the reviewed catalog and the editing rules exist.
Only the read of the record and the state of a row are new. A second set of
editing rules, a rebuilt management page and a check that runs a trial call were
rejected: each adds something to maintain or could disagree with the runtime.

## Design

Flow: Select an agent → **Tools** → open a row → change actions or constraints, or
remove the tool. **Add a reviewed tool** → filter → choose → its row opens. **Manage
tools and connections** → dialog → close → the tab shows the result. Save and
publish as today.

Layout: As pictured in the issue. A row shows icon, name, "read only" and connection,
with the state at the right, and opens in place. Below the rows: **Add a reviewed
tool**, the note, **Manage tools and connections**. Text wraps in the narrow drawer.

Reading order: Rows, each with its open content (state details, actions, constraints
with the sentence that each call checks its input, warning, **Remove from agent**);
**Add a reviewed tool**; the note; **Manage tools and connections**.

Accessible use: A row is a button that says whether it is open. States are words. A
disabled choice has its reason as its description, and a refused constraint is tied
to its field. Loading and the refused last action are a status, failure is an alert.
Removing a row moves the focus to the next row, or to **Add a reviewed tool**. Closing
a dialog returns the focus to the button that opened it.

Impact: Editors see which tools are blocked, which no page shows today. No other
role gains access. The main threat is a caller without the editor role reading
which tools are blocked: the server checks the role before any read, and refusals are
audited. The answer holds only identifiers and nothing is written. One small read
runs when an editor selects an agent and after a publication.

Rollout: Off in every environment, because v2 is. Before v2 is first switched on
anywhere, the independent privacy and security review tracked in #297 must also
cover this endpoint.

Success and failure checks: No tool shows Reviewed if its calls are refused for another
reason than their input. When the record can't be read, every row says "State
unknown" with **Retry**, and editing keeps working. Other callers get no data; the legacy shell has no endpoint.

Recovery: Leave v2 unselected or revert the change. No data needs restoring.

1. `services/agent_tools.py`: the state of a row, as a pure function. It uses the
   catalog and schema checks that a call uses. `CapabilityPolicy` stays unchanged.
2. `api/agent_tools.py`: the endpoint, mounted beside the agent history in
   `composition.py`, for v2 only.
3. `state/agent_tools.py`: loads the blocks for the selected agent, again after a
   publication, and drops an answer for an earlier selection. It holds the open row,
   the filter and the messages, and uses the editor's draft for changes. The
   composition also hands the names of the known destinations to `EditorServices`.
4. `pages/studio_inspector/tools.py`: the tab. `pages/studio_inspector/manage_tools.py`:
   the dialog, which shows today's `tools()` from `pages/tools.py` unchanged.
5. `state/editor_draft.py`: one method that adds a reviewed tool to an agent, one that
   removes it, and the schema check for constraints. `state/configuration_editor.py`:
   rows of a tool that left the reviewed catalog no longer raise an error. The check
   and the rows change only with one switch, `EditorServices.v2`. It is off by default,
   `composition.py` sets it from `registry.v2`, and the draft carries it.
   `services/configuration_validation.py`: a name for the existing limit of 128.
6. Shared edits of a few lines: `pages/studio.py` drops the Tools section, shows a hint
   when nothing is selected, and opens the dialog from there and from the narrow
   **Tools** button. The canvas isn't touched (#397).
7. `docs/configuration-guide.md`: a table of the four states. `docs/management-frontend.md`:
   the modules and the endpoint.

#407 and #405 fill the neighbouring tabs in their own files. `main` is merged before
the first code change and before the last push of each session.

Checks: tests with the switch off prove that today's page behaves as before; one test compares the state of a row with the runtime's decision for every
combination of problems; contract tests for the endpoint's data and access; browser
tests for adding, the last action, refused changes and the dialog, added to the
existing Studio tests; one keyboard journey. Browser tests wait for what the page
shows, never for a time. Then `ci.py check` and CI. See [quickstart](quickstart.md).

## Constitution Check

Before and after design: one disabled increment exception (X), which needs the
approver's explicit consent. The independent privacy and security review of the new
endpoint would be deferred until before v2 is first switched on, with the reviews
that #297 tracks.

Proof that it stays off: existing tests show that no checked-in environment selects v2
and that missing or invalid settings, upgrades and rollback keep the legacy shell. T002
extends the test that the legacy shell has no such endpoint. T001 and T004 prove that
today's page behaves as before: the legacy composition leaves the switch off, and
without it the shared code does what it does today. After approval, the
ledger records the exception, its owner (@marvinbuss) and this proof.

The endpoint uses the existing sign-in, session boundary, service identity and
denial audit (I, II, IV, V), and logs no content (VII). No infrastructure change
(VIII). Tests come first (IX), docs change with the code (III), and the tab meets
WCAG 2.2 AA (XVII). A person approves before code (XI). No shared harness file
changes (XIII). Merging activates nothing.
