# Decisions — #355

## Where request and decision are stored

- **Decision**: One optional part of the stored draft, written on condition that the draft is unchanged.
- **Rationale**: The store then decides which of two approvers was first, and request, decision and content can't disagree.
- **Alternatives considered**: A separate document needs a second check and its own expiry. The audit log is no source for decisions.

## What an approval refers to

- **Decision**: A digest of base and graph, and the ID of the request.
- **Rationale**: Writing the approval changes the draft's store version, so that version can't identify the content. The digest can.
- **Alternatives considered**: The store version, or a counter that every write path has to remember.

## An owner's open page after a decision

- **Decision**: A save from a page opened before the decision gets the existing 409 and keeps the edits on the page.
- **Rationale**: That is today's answer to a draft that changed elsewhere. The save would end the approval, so the owner should see it first.
- **Alternatives considered**: A second version for the content only. It would let a save end an approval that the owner never saw.

## Where publishing is refused

- **Decision**: In the repository's `publish`, refusing by default when approval is required.
- **Rationale**: The editing pages, access tokens, the default prompts command and drafts all pass it. A path added later is refused too.
- **Alternatives considered**: Checks in each API leave the maintenance command and later paths open.

## Refusal

- **Decision**: 422 with the code `approval_required` and a sentence.
- **Rationale**: Callers already handle refused configurations this way.
- **Alternatives considered**: 403 suggests a missing role, and 409 suggests that reloading helps.

## Reaching approvers and the owner

- **Decision**: One stored event for the role that leaves out the owner, and one for the result that only the owner sees.
- **Rationale**: Needs no directory permission. The issue asks that the owner gets the result, which #146 can't address yet.
- **Alternatives considered**: One event per approver needs a list of them. A result for all editors would tell everybody about a rejection.

## Settings

- **Decision**: `CALLER_APPROVER_ROLE` and `CALLER_DRAFT_APPROVAL=required`. Terraform passes only the role.
- **Rationale**: Both are absent by default, which keeps the reviewed fingerprint. A deployed console refuses the second one, so a Terraform value could only break a start.
- **Alternatives considered**: Requiring approval as soon as a role is named. An environment without approvers could then never publish.
