# Implementation Plan: Console v2 · Releases draft review and rollback

**Branch**: `copilot/feature-console-v2-draft-review-rollback` | **Date**: 2026-12-26 | [Spec #154](spec.md)

## Summary

Add draft rows and a review card to the Releases page of the disposable draft
host. Two new read endpoints list drafts and return one draft's changes. One new
action on the existing draft command loads an earlier revision into the editor's
own draft. Change rows and line comparison come from #138, draft writes from
#129. See [decisions](research.md), [data](data-model.md) and the
[contract](contracts/draft-review.md).

Evidence: {"track":"high-risk","reason":"intentChanged, interaction, interface, data, access, security, privacy, destructive","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","integrity","transition","impact","rollout","success and failure checks","recovery","diagram","diagram index","tasks","current scope"]}

## Technical Context

Existing Python 3.15, FastAPI and Reflex management application. Drafts live only
in the in-memory store of the synthetic host that #129 added. No new service,
dependency, setting, index, shared helper or infrastructure.

Rationale: The draft service of #129 already checks owner, version and live
revision in one conditional write, so loading a revision becomes one more action there and gets
the same protection. Reading gets its own module without any write method, so it
can't change a draft. Rejected: a new store or audit trail (the issue rules it
out), a restore that changes live directly (publishing must stay the only way)
and a merge of the old revision into an existing draft (the issue decided on
replacing).

## Design

Flow: Open Releases → drafts load above the live revision, which stays selected
→ select a draft → read its changes and lines → its author may discard one
change or all, after confirming, or use today's **Review and publish**. On an
earlier revision: **Load into my draft** → without a draft it loads; with one,
confirm the replacement or cancel → the loaded draft opens for review → publish
with today's action. A refused load says why and keeps the current draft.

Layout: The list card on the left shows drafts above the revisions, the user's
own first. The card on the right shows the selected draft or, as today, the
selected revision or comparison. Below 1180 px the cards stack.

Reading order: Header, own draft, other drafts and revisions. Then the right
card: title, author and time, notices, steps, changes, the selected change's lines,
history. The actions follow the title.

Accessible use: The existing row, button, dialog and status components, by
keyboard and with visible focus. Steps are an ordered list that states each
step's state in words. Dialogs return focus to their opener, or to the selected
row when the opener is gone. Notices are statuses and failures alerts.

Diagram: One flow for loading a revision and publishing it, added to the existing
Mermaid draft flow in `docs/configuration-guide.md`. It shows no draft, replace,
cancel, refused and published.

Diagram index: The flow keeps its place under "Personal drafts in the disposable
host" in `docs/configuration-guide.md`, next to the steps it explains.

1. `adapters/draft_repository.py`: draft ID and author name on the draft, draft
   ID on the command. `adapters/draft_reader.py`: list, read and history without
   any write. They share #129's validation of a stored draft.
2. `services/draft_review.py`: the draft's changes against live now, notices and
   history. `api/draft_review.py`: the two endpoints, mounted only by the
   synthetic draft composition.
3. `services/drafts.py`: the `load` action.
4. `components/draft_rows.py`, `components/draft_card.py` and
   `state/draft_review.py`: the rows, card and page state.
   `pages/releases.py` shows them only when the draft host asks for them.
5. The two **Save draft** buttons say that other editors can read the draft.
6. `docs/configuration-guide.md`, `docs/management-frontend.md` and
   `docs/security.md`.

Impact: In the test host, editors can newly read colleagues' unpublished prompts
and sign-in names. Main threats and answers: reading turns into changing (the
reader has no write method, and a colleague's answer holds no version); someone
without the role asks for a draft (role checked on the server for each call, no
data in the refusal); a stale confirmation destroys newer work (version, live
revision and an explicit `replace` must all still match); content or names leak
into logs (neither is ever logged or put in a receipt). No deployed user, cost
or resource changes.

Rollout: Off in every environment, because only the synthetic composition mounts
drafts and no setting turns them on. #298 activates drafts and this review
together, after its identity, security and privacy reviews. It must also replace
the in-memory scan with a real query.

Success and failure checks: An editor reads every draft and changes only their
own; other callers get no draft data; loading works with and without a draft and
never changes live; a conflict or refusal writes nothing; every deployed
composition serves none of the new routes and shows today's Releases page.

Recovery: Revert the change and destroy the test host. No published or deployed
data needs restoring. A replaced or discarded draft can't be brought back, which
the confirmation says.

Checks: unit, contract and integration tests for reading, changing, discarding,
loading and conflicts; one browser journey in both themes; `ci.py check` and CI.
See [quickstart](quickstart.md).

## Constitution Check

Before and after design: one disabled increment exception (X), proposed in the
[ledger](gates.md#enhanced-review-decision--proposed) and granted only with the
approval. The increment is reversible and inactive everywhere; #298 owns the
deferred reviews. The existing session, role and origin checks stay in force (I,
II, IV, V). Content and names are never logged (VII). No infrastructure change
(VIII). Tests come first (IX), docs change with the code (III), nothing is added
without a use here (XVI), and the page meets WCAG 2.2 AA (XVII). Specification
129 stays unedited (XIII). A person approves before code (XI).
