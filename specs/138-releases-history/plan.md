# Implementation Plan: Console v2 · Releases history and compare

**Branch**: `marvinbuss-138-console-v2-releases-history` | **Date**: 2026-12-25 | [Spec #138](spec.md)

## Summary

Add an editor-only `/releases` page to the v2 shell. Two new read-only
endpoints list revisions and compute the changes between two of them. The page
shows the list on the left and the selected revision or a comparison on the
right. Two shared components render a change row and a line comparison so that
#154 can reuse them. See [decisions](research.md), [data](data-model.md) and
the [contract](contracts/releases.md).

Evidence: {"track":"high-risk","reason":"intentChanged, interaction, interface, access, privacy","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","impact","rollout","success and failure checks","recovery","tasks","current scope"]}

## Technical Context

Existing Python 3.15, FastAPI and Reflex management application on the existing
Azure Container Apps host. It reads the existing Cosmos container. No new
service, runtime dependency, setting, index or stored field. The accessibility
check adds one test-only package, `axe-playwright-python`.

Rationale: The configuration repository, editor check, problem responses and
page components already exist, so the feature adds one query, one pure
comparison function and one page. Python's `difflib` compares lines. A diff
package, a second store of precomputed changes and a comparison in the browser
were rejected: each adds something to maintain or sends more prompt text to the
browser than the editor asked for.

## Design

Flow: Open Releases → the live revision is selected → choose another revision
or **Load more** → choose a change → read its lines. **Compare revisions** →
the previous and live revisions are preselected → pick any two → choose a
change → **Close** returns to the selected revision.

Layout: Page header with **Compare revisions**, then two cards. The left card
lists revisions. The right card shows the selected revision or the comparison.
Below 1180 px the cards stack.

Reading order: Header, revision list, then the right card: title, date and
author or the two pickers, the changes, and the lines of the selected change.

Accessible use: Native buttons for rows and changes with their selected state,
the existing select control for pickers, and visible focus. Added, removed and
unchanged lines carry a sign and spoken words, not only colour. **Close**
returns focus to **Compare revisions**, and **Load more** moves it to the first
new row. Loading is a status and failure an alert.

Impact: Editors can newly read past prompts and past publishers' names. No other
role gains access, content is never logged and no revision is written. The main
threat is an editor reading text that was removed from the live revision on
purpose; the deferred review decides whether that needs a limit. No new resource
or running cost: the page only adds reads that an editor starts.

Rollout: Off in every environment. Before v2 is first switched on anywhere, the
deferred privacy and security review and a check of the history listing against a
real Cosmos DB account with synthetic data must pass (#297).

Success and failure checks: Editors list and compare revisions; other callers are
refused without data; the legacy shell serves no history endpoint.

Recovery: Leave v2 unselected or revert the change. No data needs restoring.

1. `adapters/configuration_repository.py`: one paged listing that loads no
   prompts. `services/revision_changes.py`: pure titles and comparison.
2. `api/releases.py`: the two endpoints, mounted only when the registry is v2.
   They reuse the configuration API's denial audit, moved to a shared helper.
3. `components/changes.py`, `state/releases.py` and `pages/releases.py`: the
   shared components, page state and page, registered in `V2` only.
4. `docs/configuration-guide.md` and `docs/management-frontend.md`.

Checks: targeted unit, contract and integration tests for listing, access and
comparison; one keyboard journey in both themes; the existing contrast and
axe checks on the page; `ci.py check` and CI. See [quickstart](quickstart.md).

## Constitution Check

Before and after design: one disabled increment exception (X), recorded in the
[ledger](gates.md). The independent privacy and security review of history access
is deferred until before v2 is first switched on; @marvinbuss owns it and #297
tracks it. The page reads through the existing identity, session boundary and
service identity (I, II, IV, V). Content is never logged (VII). No infrastructure
change (VIII). Tests come first (IX), docs change with the code (III), and the
page meets WCAG 2.2 AA (XVII). A person approves before code (XI); the ledger
records where that order was not kept. Merging activates nothing (#297).
