# Implementation Plan: Console v2 · Releases approval by a second person

**Branch**: `copilot/feature-console-v2-approval-process` | **Date**: 2026-12-27 | [Spec #355](spec.md)

## Summary

The stored draft gains one optional part: the request and its decision. The owner
writes it with a request, an approver with a decision, and every change to the
draft ends it. The repository method that every publish already passes refuses
unless its caller hands it an approval. Works only in the disposable draft host.
See [decisions](research.md), [data](data-model.md) and the
[contract](contracts/release-approval.md).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, access, security, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

## Technical Context

Existing Python 3.15, FastAPI and Reflex management application, its Cosmos DB
configuration and notification stores, the PowerShell identity script and
Terraform. Drafts live only in the synthetic host's in-memory store. No new
service, store, dependency, permission or background job.

Rationale: The store's conditional write already decides which of two changes to a
draft was first, so request, decision and content belong in one document. The
repository's `publish` is the only method that replaces the live revision, so one
check there covers every path. Rejected: a separate approval store (it could
disagree with the draft), a check in each API (one could be forgotten) and reading
the role's members from the directory (a new permission).

## Design

Flow: The owner's card checks the draft → **Request review** → every approver except the owner sees a notification → it opens the draft on Releases → the approver reads the changes and selects **Approve**, or **Reject** with an optional reason → the owner sees the result on the card and as a notification → **Publish**. A change in between ends the request or approval, and the card says why. If two approvers act, the second sees the first result. After an unknown result the page reads the draft and sends nothing again.

Layout: The **Approval** section sits in **Ready to publish?** between the checks and the release note. On a colleague's draft the **Approval** card takes the same right column. Both move below the review under 1400 px, as in #166.

Reading order: In the owner's card: result, problems, warnings, passed checks, approval, note, publish button with the first reason why it can't be used. In the approver's card: heading, who asked and when, status or reason, actions.

Accessible use: Existing buttons, chips, notices and dialog, all by keyboard and with visible focus. Each status has a word and an icon besides its color and is announced. A disabled button is described by its reason. The dialog returns the focus to **Reject**, and a finished action moves it to the status.

Diagram: One Mermaid sequence of owner, console, approver and live configuration: request, notification, approve or reject, a change that ends the approval, and the publish check.

Diagram index: `docs/configuration-guide.md`, "Personal drafts in the disposable host", directly after the existing draft flow. The security, frontend, setup and environment guides link to it.

1. `services/release_approval.py` (new): the rules. Digest of the content, when a
   request is possible, who may decide, what a change does to the record, and the
   sentence for each state. No storage and no HTTP.
2. `adapters/draft_repository.py`, `adapters/draft_reader.py`,
   `services/drafts.py`, `services/draft_review.py`, `services/audit.py`,
   `adapters/audit_repository.py`, `api/drafts.py`, `api/draft_review.py` and
   `security.py`: store request and decision, check role and owner, write the audit records and return
   the status.
3. `adapters/configuration_repository.py`: the check in `publish`, and
   `publish_reviewed` as the only way to pass an approval. `settings.py`,
   `live.py`, `composition.py` and `services/apply_default_prompts.py`: the setting
   and the refused start. `api/configuration.py` and `services/issue_wording.py`:
   the code and sentence for the refusal.
4. `models/notifications.py`, `services/notifications.py`,
   `adapters/notification_store.py` and `api/notifications.py`: three events, the
   approver role and two optional address fields. `security.py` and
   `components/profile.py`: the role on the user card.
5. `code/infra/scripts/identity/Initialize-Identity.ps1`,
   `code/infra/terraform/app_environment/` and, in `code/tools/scripts/`,
   `validate_environment.py` and `check_environment.py`: the optional role name.
6. `components/approval_section.py`, `components/approval_card.py` and
   `state/release_approval.py` (new): section, approver's card and their actions.
   `components/release_card.py`, `state/release_card.py`, `state/draft_review.py`,
   `components/draft_card.py` and `pages/releases.py` get a few lines each, because
   #347 changes the page too.
7. The five guides that the issue names, and the short notification section of
   `docs/architecture.md`, which says who an event can address.

**The publish check.** With approval required, `publish` refuses with the code
`approval_required` before it writes. Only `publish_reviewed`, which the draft
repository calls, can pass an approval, and only after that repository compared the
stored approval with the content it is about to publish. The same batch deletes the
draft on condition that it hasn't changed since, so an approval can't vanish in
between. `initialize` stays exempt and only writes when there is no configuration
yet. The page only shows what the server decides.

**Bound to the content.** A request stores a digest of the draft's base and graph.
A decision names the request that the approver's page showed. A change ends the
request, so a decision on older content finds no open request. Publishing computes
the digest again, so a write path that forgot to end the approval still can't
publish.

**Who may decide.** Session, origin, editor role and approver role are checked for
each decision and again directly before the write. Owner and approver are compared
by their account ID, never by name. A role lost later changes nothing. A decision
writes only the approval part: it can't change the draft's content, base, owner or
lifetime, and the approver never gets the draft's version or its owner's ID.

**Settings.** `CALLER_APPROVER_ROLE` names the role. `CALLER_DRAFT_APPROVAL` is
absent or `required`. The console refuses to start if approval is required without a
role, and always in a deployed console, because that has no drafts yet. Terraform
passes only the role name, and only if it is set. #297 adds the other setting there
when an environment can use it.

**Notifications.** #146 can address roles, but neither the new one nor a single
person. The new events add the role `approver`, `exceptFor` (the owner, for a
request) and `onlyFor` (the owner, for a result). The query filters both, so other
people's events don't use up the list of 100. Nothing else changes.

Impact: Approvers can change one part of a colleague's draft, which only its owner could change until now. Threats and answers: approving one's own draft (compared by account on the server); content changed after the approval (digest and conditional write); a stale page (request ID); publishing around the approval (one check, one test for all paths); a forged or replayed request (existing session, origin and operation checks); a secret or markup in the reason (secret detection, plain text); the reason in logs, audit records or notifications (copied to none, and tests search for it). An administrator who can change settings can switch approval off; that is the intended way in an emergency and visible in the deployment. No cost change.

Rollout: Off everywhere. Only the synthetic composition mounts drafts, and a deployed console refuses the setting. #297 assigns the role and switches approval on, after #298 has finished the deferred security and privacy reviews and switched on drafts.

Success and failure checks: Request, approve and publish works, and so does rejecting with a reason. An own, changed, updated or unapproved draft and every publish without a draft change nothing in live. Of two decisions one counts. With the setting off, the existing publish tests pass unchanged. The reason is in no log, audit record or notification.

Recovery: Revert the change and destroy the test host; no deployed draft can hold a request. Switching the setting off lets owners publish alone again and needs no data change. The created role can stay or be removed by hand, as nobody has it.

Checks: pytest unit, contract and integration tests for rules, publish paths, audit and notifications; Pester for the identity script; Terraform tests with mocked providers; one keyboard browser journey in both themes; Ruff, Pyright and the other checks of `ci.py check`; CI. See [quickstart](quickstart.md).

## Constitution Check

Before and after design: one disabled increment exception (X), proposed in the
[ledger](gates.md#enhanced-review-decision--proposed) and granted only with the
approval. The increment is reversible and inactive everywhere; #298 owns the
deferred reviews. Role, owner and origin are checked on the server for each action
(I, II, IV, V). Reasons and names stay out of logs, and audit records hold only
references (VII). The role is optional in Terraform and created with preview (VIII).
Tests come first (IX), docs change with the code (III), nothing is added without a
use here (XVI), and the page meets WCAG 2.2 AA (XVII). Other features' directories
and shared assets stay unedited (XIII). A person approves before code (XI).
