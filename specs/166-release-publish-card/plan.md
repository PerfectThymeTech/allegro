# Implementation Plan: Console v2 · Releases check, release note and publish

**Branch**: `copilot/feature-console-v2-releases-check-publish` | **Date**: 2026-12-26 | [Spec #166](spec.md)

## Summary

Move check, update and publish from the dialog to a card on the Releases page of
the disposable draft host. The page uses the existing review, update and publish
operations of #129. Publishing accepts one optional release note, stored as one
more field of the publication record. One new module turns validation issues into
sentences. See [decisions](research.md), [data](data-model.md) and the
[contract](contracts/release-publish.md).

Evidence: {"track":"high-risk","reason":"intentChanged, interaction, interface, data, security, privacy, breaking, irreversible","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","integrity","transition","impact","rollout","success and failure checks","recovery","diagram","diagram index","tasks","current scope"]}

## Technical Context

Existing Python 3.15, FastAPI and Reflex management application with its Cosmos
DB configuration store; drafts live only in the synthetic host's in-memory store.
No new service, storage, dependency, setting, endpoint or infrastructure.

Rationale: The draft service already checks role, draft version and live revision
again inside one conditional write. Adding the note to that write gives it the
same protection and keeps note and revision together. Rejected: a separate note
store (note and revision could differ), a note in the draft (the issue decided
against it), a second validation for the card (it could disagree with the
server) and an automatic retry after an unknown result (the issue rules it out).

## Design

Flow: Open Releases from the top bar or the menu → the user's draft is selected
or chosen → the card checks it → fix problems on the editing pages, or update an
outdated draft → confirm voice instructions or platform rules if they changed →
write a note if wanted → **Publish R14** → the new live revision is selected and
its card says who uses it. A refusal keeps the note and says why. If the draft or
live changed, nothing is published and the card checks again. After an unknown
result the page reads the draft and the revision list, says what is live and
sends nothing again.

Layout: Three columns while the user's own draft is selected: revision list,
review, card. Below 1400 px the card moves under the review; below 1180 px all
cards stack, as today. Every other selection keeps today's two columns.

Reading order: List, review, card. In the card: heading, result, problems,
warnings, passed checks, update choices or confirmation, note with its counter,
publish button with the first reason why it can't be used.

Accessible use: Existing buttons, fields, notices and radio groups, by keyboard
and with visible focus. The result is a status and refusals are alerts, each with
a word and an icon besides the color. The reason describes the button. Focus
moves to the result after publishing and stays on the button after a refusal.

Diagram: The existing Mermaid draft flow in `docs/configuration-guide.md` gains
the check, the note, a refused publish and the unknown result that reads what is
live. No second diagram.

Diagram index: The flow keeps its place under "Personal drafts in the disposable
host" in `docs/configuration-guide.md`, next to the steps it explains.

1. `services/issue_wording.py` (new): issue and draft content → sentence. Names
   come from the draft by position or key. State modules use it on the server;
   the browser gets sentences only, no paths, rule names or draft content.
2. `models/configuration.py`, `services/configuration_publication.py`,
   `adapters/configuration_repository.py`, `adapters/draft_repository.py`,
   `services/drafts.py` and `api/drafts.py`: check the note and pass it through
   to the publication record.
3. `services/revision_changes.py` and `api/releases.py`: title and note.
4. `components/release_card.py` and `state/release_card.py` (new): the card and
   its check, update, confirmation, note and publish. `state/drafts.py` keeps the
   pill, the badge and the editing pages' discard; its review and apply move.
5. `components/draft_review.py`: the pill and the button stay and open Releases
   with the draft selected; the dialog goes. `pages/releases.py` and
   `components/draft_card.py`: third column and step texts.
6. `state/draft_review.py`: sentences for refused discards and loads, and
   **Retry** when the revision list can't be read after a discard (#395).
7. `docs/configuration-guide.md`, `docs/management-frontend.md`,
   `docs/security.md`, `docs/runbooks/configuration-updates.md`,
   `code/contracts/README.md` and the generated schema.

**Publishing.** `DraftRepository.publish` keeps its checks: role, draft version,
live revision and deadline, before the write and again inside it. The write is
conditional on the live ETag. The card sends only the versions of its last check
and never decides whether publishing is allowed.

**Unknown result.** Every answer other than success, 401, 403, 409, 413 and 422
counts as unknown, including 503 and a lost connection. The card then reads the
draft's state and the revision list, as it also does after 409. A published draft
shows as published; an open one is checked again and waits for the editor. If the
first write still lands later, a new publish fails with 409, because live has
changed. The server checks the role once more after the write, so a refusal can
follow a publish in that rare case. The card then says that access was refused
and that a colleague can see on Releases what is live, not that nothing happened.

**Older revisions and older consoles.** The note is optional, so revisions
without one stay readable. An older console refuses a revision with a note:

- An earlier revision with a note: the older list doesn't check earlier rows and
  shows the automatic title. Its details and comparisons say "Changes
  unavailable" and the rest of the page works. A test locks this.
- A live revision with a note: the older console can't read it at all, and the
  runtime gets its configuration from there. So before going back, publish once
  without a note and check that the live revision has none. The guide and the
  runbook say this first. Until #298 only the test host can hold a note, so no
  environment needs the step.

Impact: A published note can't be changed or deleted, and every editor of the
environment can read it. Threats and answers: a secret in the note (secret
detection before anything is written); note text in a log, audit record, refusal
or the runtime's configuration (it is copied to none of them, and tests search
for it); note text shown as markup (always plain text); publishing something other
than what was checked (conditional write); a role lost in between (checked at the
write); two publishes after a timeout (never sent again). Secret detection can
miss personal data or unusual secrets, so the field says that the note stays and
who can read it. No cost or resource changes.

Rollout: Off in every environment, because only the synthetic composition mounts
drafts and passes a note, and no setting turns them on. #298 switches on drafts,
review and publishing together after the deferred security and privacy reviews.

Success and failure checks: An editor publishes with and without a note; an
outdated draft, changed live, lost role, refused note or missing confirmation
publishes nothing; an unknown result sends one publish only; every rule has a
sentence without internal names; every deployed composition serves none of the
draft routes and shows today's Releases page.

Recovery: Revert the change and destroy the test host; no deployed revision has a
note. After #298, going back needs the step above first. A note can't be taken
back: if a secret got into one, replace the secret where it is used. The runbook
says so.

Checks: unit, contract and integration tests for wording, note, publish and
privacy; one keyboard browser journey in both themes; `ci.py check` (static,
schema and documentation checks) and CI. See [quickstart](quickstart.md).

## Constitution Check

Before and after design: one disabled increment exception (X), proposed in the
[ledger](gates.md#enhanced-review-decision--proposed) and granted only with the
approval. The increment is reversible and inactive everywhere; #298 owns the
deferred reviews. The existing session, role and origin checks stay in force (I,
II, IV, V). The note is never logged or audited (VII). No infrastructure change
(VIII). Tests come first (IX), docs change with the code (III), nothing is added
without a use here (XVI), and the page meets WCAG 2.2 AA (XVII). Other features'
directories and shared assets stay unedited (XIII). A person approves before code (XI).
