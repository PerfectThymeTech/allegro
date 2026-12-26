# Implementation Plan: Console v2 · Datasets page

**Branch**: `copilot/feature-console-v2-datasets` | **Date**: 2026-12-26 | [Spec #130](spec.md)

## Summary

Add a `/datasets` page to the v2 shell: one page module, one state module and one
registry entry. The state calls the evaluation service of #119 directly. See
[decisions](research.md), [data](data-model.md) and [validation](quickstart.md).

Evidence: {"track":"high-risk","reason":"intentChanged, interaction, access, privacy","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","impact","rollout","success and failure checks","recovery","tasks","current scope"]}

## Technical Context

Existing Python 3.15 and Reflex 0.11 management application on the existing Azure
Container Apps host. Datasets stay in the Cosmos containers of #119. No new
dependency, setting, API, shared helper, stored field or resource.

Rationale: The service already enforces roles, limits, versions and conflicts, so
the page only shows and calls it, as the issue asks. A new API, background reads
and automatic merging of conflicting changes were rejected: each adds code that
no requirement needs.

## Design

Flow: Open Datasets → the first or linked dataset is selected → open a case.
**New dataset** or **Add case** → fill in the dialog → **Save** → the new version
is shown and a message names it. **Remove** → confirm. **Versions** → open one →
**Back to latest**.

Layout: Page header with **New dataset**, then two cards. The left card has the
source filter, total and table. The right card has the dataset's facts, actions
and cases. Below 1180 px the right card follows the left one. An older version
replaces the right card's content, with a read-only notice above it.

Reading order: Header, filter, total, table, then the details: read-only
notice, name, facts, actions and cases.

Accessible use: The existing keyboard table, segmented filter, fields and Radix
dialogs. A case opens with a native disclosure button. A dialog returns focus to
the button that opened it; after a removal, focus goes to the cases heading.
Results are a status, failures an alert, and each field error belongs to its field.

Impact: Testers and editors can newly read the names of the people who saved each
version. The main threats are a tester changing data, content leaking into logs or
addresses, and one editor overwriting another. The service checks the role on every
call, only the dataset ID enters the address, and every save names the version it
started from. Agent names from the live revision go only to editors; testers get
only the note about a missing agent. No new resource or running cost: each action
makes a few small reads.

Rollout: Off in every environment. The page needs the v2 shell (#297) and the
evaluation setting (#273), and neither is set anywhere. The deferred independent
privacy review under #273 must pass before the setting is first used. Existing tests
prove that both are off everywhere, that wrong values are refused and that going back
changes nothing ([validation](quickstart.md#stays-off)).

Success and failure checks: Testers and editors read every version; only editors
change; the legacy shell has no page; without the setting nothing is read. A
conflict or an unclear save keeps the typed text and never saves twice.

Recovery: Leave v2 or the setting unselected, or revert the change. Stored datasets
stay as they are, because the page changes no format.

1. `state/datasets.py`: the caller's role from the session on every event, the list,
   filter, selection and versions, the three changes, the outcome of an unclear
   save, and the last count read.
2. `pages/datasets.py`: the page, its dialogs and one small client component that
   remembers a linked ID during sign-in and refreshes the count.
3. `page_registry.py`: the v2-only entry after Test Lab with its count.
4. Docs: `architecture.md` (the module text and existing diagram name the page),
   `management-frontend.md`, `configuration-guide.md` and `testing.md`.

`evaluation_store.py`, `frame.py` and `composition.py` stay unchanged. Merge `main`
before the first code change and before the last push, because #357 edits the
registry and the same docs.

Checks: `pytest` for the state against the existing evaluation test double and one
Playwright journey with the existing axe and contrast checks; Ruff, mypy and docs
checks through `ci.py quick` and `ci.py check`; CI runs the full suites.

## Constitution Check

Before and after design: one disabled increment exception (X). The independent
privacy review of the shown author names is deferred to #273, owned by @marvinbuss;
the approval question asks for it and the ledger records the answer. Reads and
writes use the existing session, role checks and service identity (I, II, IV, V).
Content is never logged (VII). No infrastructure change (VIII). Tests come first
(IX), docs change with the code (III), and the page meets WCAG 2.2 AA (XVII). A
person approves before code (XI). Merging activates nothing.
