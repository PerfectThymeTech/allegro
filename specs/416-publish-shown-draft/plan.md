# Implementation Plan: Publish only the draft that the page shows

**Branch**: `copilot/fix-draft-publishing-issues` | **Date**: 2026-12-27 | **Spec**: [#416](spec.md)

## Summary

The check sends the ID and version of the draft that the page shows, and **Publish**
sends the ID next to the version it already has. The server refuses another draft
with its existing conflict answer, and the page loads the draft again. A refused
update returns item names from the configuration that was refused. See
[decisions](research.md), [data](data-model.md) and the
[contract](contracts/draft-check.md).

The Overview reads the same check for its summary. It has shown no draft yet, so its request stays without an ID and a version and works as before.

Rationale: The server always answers for the editor's open draft, so only the server can compare it with the one the page means in the same read. The version check for this already exists and is reused; the ID makes the intent explicit, as the issue asks. The refused configuration exists only on the server, so the names have to come from there.

Checks: One new test per user story fails without the fix and passes with it. The existing draft, card, approval, audit and Overview tests pass, `ci.py check` passes, and Project checks run the complete suite in CI. See [quickstart](quickstart.md).

Evidence: {"track":"standard","reason":"interaction, interface","required":["spec","ledger","scope","expected outcome","requirement link","visual decision","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15, FastAPI and Reflex in `code/management`; pytest. Drafts live only in
the synthetic host's in-memory store. No new dependency, setting, endpoint, stored
field, permission or log event.

## Design

Flow: The page checks the draft it shows. If the server refuses, the page reads the list and the draft once more. A draft that is still open is checked again, and the card says that it was loaded again. A draft that is gone shows how it ended and **Show live revision**. **Publish** sends the checked draft's ID; if it is refused, nothing is published and the existing reload follows.

Layout: Unchanged. The new sentence uses the place in **Ready to publish?** where the card already says why an action did nothing.

Reading order: Unchanged. The sentence comes where a refused publish or update is explained today.

Accessible use: That place already announces its text. If the check finds that the draft is gone, its button disappears, so the focus moves to the page's status as after the other actions.

1. `api/drafts.py`, `services/drafts.py`: the check takes `draftId` and `version`
   together, or neither, and publish requires `draftId`. The access check already
   refuses unknown query fields; it allows these two for the check only. The service
   loads the draft once, compares the ID, uses the existing `check_version` and raises
   the existing `DraftConflict`. Without the two fields it checks the open draft as
   before, which `state/overview.py` uses and which stays unedited (FR-006).
2. `state/release_card.py`: `_check` sends `review.selected` and the version that
   `_read` stored with it. After a 409 it calls `_read_rows` and `_read` and checks
   once more; a second 409 shows "The check isn't available". Only the publish command
   gets the ID, because the other commands accept exact fields and already carry the
   checked version.
3. `services/drafts.py`: for a refused `update`, `execute` raises the issues with
   `named(issues, graph)`. The card turns them into sentences without its older graph.
4. `docs/management-frontend.md`: the check, the changed draft and the names.

The sentence is "Your draft changed, or this page was open for too long. It was loaded
again.", because an expired version gives the same answer. The typed note belongs to
the draft's ID, so it stays for the same draft and is never sent with another one.

## Constitution Check

Before and after design: no violation. Ownership, role and origin checks stay on the
server and aren't weakened (I, II, IV, V). The names go only to the editor who sent the
update and aren't logged; refused names are left out (VII). Failing tests come first
(IX), the documentation changes with the code (III), and nothing is added without a
use here (XVI). The message is announced and the focus isn't lost (XVII). Other
features' directories and shared assets stay unedited (XIII). A person approves before
code (XI).
