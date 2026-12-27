# Feature Specification: Console v2 · Releases: approval by a second person

**Feature Branch**: `copilot/feature-console-v2-approval-process`

**Issue**: #355 · Part of [Console v2 #176](https://github.com/PerfectThymeTech/allegro/issues/176)

**Created**: 2026-12-27

**Status**: Draft

**Observed**: Every editor can publish their draft alone. A mistake in a prompt
or a tool assignment reaches callers without a second person having seen it.

**Expected**: An environment can require that someone other than the draft's
owner approves exactly this content before the owner can publish it.

```sdd-scope
{
  "repair": false,
  "expected": "Where an environment requires it, a draft can only be published after an approver other than its owner has approved exactly this content.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Issue #355 adds an Approval section, approver actions and notifications that editors use."},
    "intentChanged": {"value": "yes", "fact": "In an environment that requires approval, an editor can no longer publish alone."},
    "interaction": {"value": "yes", "fact": "New actions to request, approve and reject, with a reason dialog and status texts."},
    "interface": {"value": "yes", "fact": "New approval actions, notification events, audit actions, a role name and a setting per environment."},
    "data": {"value": "yes", "fact": "The draft keeps its request, decision, rejection reason and the approver's name and time."},
    "access": {"value": "yes", "fact": "A new approver role may decide on a colleague's draft, which only its owner can change today."},
    "security": {"value": "yes", "fact": "The server must bind the approval to the reviewed content and refuse the owner's own approval."},
    "privacy": {"value": "yes", "fact": "Names of requesters and approvers and a free-text reason are stored; the reason must stay out of logs and audit records."},
    "breaking": {"value": "no", "fact": "The setting is off by default, and publishing then works as with #166."},
    "destructive": {"value": "no", "fact": "Requests and decisions delete no draft or revision."},
    "irreversible": {"value": "no", "fact": "A decision applies to one version of a draft; the owner can change the draft and ask again."}
  }
}
```

Acceptance scenarios: approval not required; request, approve and publish; reject with and without a reason; own draft; role missing or lost; draft changed or updated after approval; two approvers at once; publish without approval or without a draft refused.

Visual decision: The **Approval** section sits in the card **Ready to publish?** between the checks and the release note, as in the issue's image: shield icon, heading, chip "1 required", one sentence, then the status or **Request review**. For a colleague's draft with an open request, an approver sees a card **Approval** in the same place on the right: who asked and when, then **Approve** and **Reject**. Rejecting opens the existing dialog with the optional reason. On narrow windows both cards sit below the review.
Diagram decision: required

## Clarifications

### Session 2026-12-27

[Answers P355-C1](https://github.com/PerfectThymeTech/allegro/pull/435#issuecomment-8115612160), decided by Copilot under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685). They were posted from @marvinbuss's account and are not
his personal decisions.

- Q1: Where does it work after the merge? → A: only in the test host. The
  independent security and privacy reviews move to #298 and must be finished
  before drafts are switched on.
- Q2: Does the server refuse a publish that doesn't come from an approved draft?
  → A: yes, every one, where approval is required. Only the very first
  configuration of a new environment is exempt. The console refuses to start if
  approval is required while drafts are off.
- Q3: Does a change to the draft end an open request? → A: yes, and the card says why.
- Q4: Is there a notification for a lost approval? → A: no. The card and the
  audit log show it.
- Q5: Does an open request that ends through a change get an audit record? → A:
  yes, the same record as a lost approval (agent decision Q5).
- Q6: Does a rejection disappear when the owner changes the draft? → A: no. It
  stays until the owner asks again, because they need the reason while they work
  on it (agent decision Q6).
- Q7: Who sees the result and the reason on a colleague's draft? → A: every
  editor, read-only. Only an approver gets the actions (agent decision Q7).
- Q8: What happens to requests when the setting is switched off? → A: they have
  no effect, and the server refuses new requests and decisions (agent decision Q8).
- Q9: Are names in notifications deleted with the draft too? → A: no.
  Notifications keep the name for 30 days, as #146 decided (agent decision Q9).
- Q10: Does the user card list the role for someone who isn't an editor? → A: no,
  because the role has no effect then (agent decision Q10).
- Q11: Can an approver decide after live has moved on? → A: yes. The page says so,
  and publishing still needs **Update draft**, which ends an approval (agent
  decision Q11).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Publish only what a second person approved (Priority: P1)

An editor asks for a review, an approver reads the changes and approves, and the
editor publishes.

**Independent Test**: With approval required, request as one person, approve as
another and publish as the first.

1. **Given** approval is required and the draft has no approval, **When** its
   owner tries to publish, by any means, **Then** the server refuses and the card
   says that an approval is missing.
2. **Given** a draft without validation errors that is based on live, **When**
   the owner selects **Request review**, **Then** the card says when they asked,
   and every approver except the owner gets a notification.
3. **Given** a draft with errors, without changes or not based on live, **When**
   the card shows it, **Then** **Request review** is disabled and says why.
4. **Given** an open request, **When** an approver opens the draft and approves,
   **Then** the owner sees the approver's name and the time, gets a notification
   and can publish.
5. **Given** an approved draft, **When** it changes in any way, including
   **Update draft**, **Then** the approval is gone and the card says why. The
   same goes for a request that is still open.
6. **Given** approval is required, **When** someone publishes without a draft,
   for example from today's editing pages, with an access token or with the
   default prompts command, **Then** the server refuses.

### User Story 2 - Send a draft back (Priority: P1)

An approver rejects a draft and can say why.

**Independent Test**: Reject with a reason and read it as the owner.

1. **Given** an open request, **When** the approver rejects it with or without a
   reason of at most 500 characters, **Then** the owner sees the result with
   name, time and reason, and gets a notification without the reason.
2. **Given** two approvers act at the same time, **When** the second action
   arrives, **Then** it changes nothing and that person sees the first result.

### User Story 3 - Decide per environment (Priority: P2)

An administrator decides whether approval is needed and who may approve.

**Independent Test**: Publish the same draft with the setting off and on.

1. **Given** approval isn't required, **When** the owner publishes, **Then** it
   works as with #166 and the card says that no approval is needed.
2. **Given** a person without the approver role, or the owner with it, **When**
   they try to approve or reject, **Then** the page offers no action and the
   server refuses.

### User Story 4 - Follow who did what (Priority: P2)

An auditor sees who asked, who approved or rejected, and who published.

**Independent Test**: Run request, rejection, new request, approval, change, new
approval and publish, and read one audit record for each step.

1. **Given** any of these steps, **When** it is done, **Then** the audit log has
   one record with person, action, draft or revision, and outcome, but no content.

### Edge Cases

- The approver has an older version of the draft open: the server refuses the
  decision, and the page loads the current draft.
- An approver loses the role before deciding: refused. After deciding: the
  approval still counts.
- Live moves on after the request or the approval: an approver can still decide, but
  publishing needs **Update draft** as today, which ends the request or approval.
- The draft is discarded, published or expires: its request and approval go with it.
- A notification leads to a request that has ended: the page says so.
- The result of a decision is unknown: the page reads the current state and
  doesn't send the decision again by itself.
- A notification can't be delivered: the request or decision still counts.
- Approval is required but no approver role is configured: the console refuses to
  start and names the setting. The same goes for drafts that are switched off.
- A new environment gets its first configuration without an approval.
- The owner saves while an approver decides: the first one counts, and the other
  has to load the draft again.
- The setting is switched off while a request is open: no approval is needed, and
  the request has no effect.
- The setting is switched on while drafts are open: they need an approval from then on.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Setting**: Each environment has a setting that requires approval. It is
  off by default. One approval is enough. The console refuses to start if approval
  is required while drafts are off or no approver role is set.
- **FR-002 Role**: A new app role allows approving. It counts only together with
  the editor role. The existing identity script creates it with preview, and
  assigns it to nobody. The user card lists it for people who have both roles.
- **FR-003 Request**: Only the owner can request a review, and only for a draft
  with changes and without validation errors that is based on live. Otherwise the
  button is disabled and says why. The server checks the same.
- **FR-004 Decision**: An approver other than the owner can approve or reject an
  open request. The server checks role, owner, request and draft version at that
  moment. The decision applies only to the version that the approver saw.
- **FR-005 Rejection reason**: Optional text of up to 500 characters, kept with
  the draft and visible to editors. The server refuses a reason that is too long
  or contains a secret, and never repeats the refused text.
- **FR-006 First decision counts**: Of several decisions on one request, only the
  first has an effect. The others are answered with its result.
- **FR-007 Lost approval**: Any change to the draft, including **Update draft**,
  ends its approval or its open request. The card says why. A rejection stays
  until the owner asks again.
- **FR-008 Publish**: Where approval is required, the server publishes only a
  draft, only for its owner and only if exactly this version is approved. It
  refuses every other way to publish and says that an approval is needed. Only
  the first configuration of a new environment is exempt. All checks and
  confirmations of #166 stay. The release note isn't part of the approval.
- **FR-009 Approval section**: Show in **Ready to publish?** whether approval is
  needed, requested, given, rejected or lost, with name and time where there is
  one. Where it isn't required, say that no approval is needed.
- **FR-010 Approver's view**: On a colleague's draft with a request or a result,
  every editor sees its status. Only an approver other than the owner
  gets **Approve** and **Reject**, and only while the request is open. The list of
  drafts shows which drafts wait for approval, so that a missed notification hides none.
- **FR-011 Notifications**: A request notifies every approver except the owner. An
  approval or rejection notifies the owner. A lost approval notifies nobody.
  Each leads to the draft on Releases, names the person and holds no content or reason.
- **FR-012 Audit**: Write one record for each request, approval, rejection, lost
  approval, request ended by a change, and publish. The publish record also names
  the draft, so that an auditor finds the approval behind a revision.
- **FR-013 Privacy**: The reason and the draft's content never appear in logs,
  audit records or notifications. Names and reason are kept with the draft and
  deleted with it. A notification keeps the person's name for 30 days, as in #146.
- **FR-014 Use and reading**: Only in v2. Everything works by keyboard and screen
  reader, in both themes and on narrow screens, and meets WCAG 2.2 AA. Color is
  never the only signal.
- **FR-015 Documentation**: The configuration, frontend, security, setup and
  environment guides describe the role, the setting and the flow, with one diagram
  of request, approval and publish.

### Key Entities

- **Review request**: Who asked and when, for one version of a draft. At most one
  is open per draft.
- **Decision**: Approved or rejected, by whom and when, for the same version, with
  an optional reason if rejected. Kept with the draft.
- **Approver**: A person with the approver role and the editor role.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With approval required, no publish by any path succeeds without an approval of
  exactly this version by someone other than the owner.
- **SC-002**: Every change to a draft ends its approval or open request.
- **SC-003**: Of two decisions sent at the same time, exactly one has an effect.
- **SC-004**: With the setting off, the existing publish tests pass unchanged.
- **SC-005**: Each step writes exactly one audit record, and no log, audit record
  or notification contains draft content or a reason.
- **SC-006**: Owner and approver complete request, approval and publish by
  keyboard alone.

## Assumptions

- Works only in the test host after the merge. #298 switches drafts on, after the
  independent security and privacy reviews are finished.
- #166 (publish card) and #146 (notifications) are merged and stay as they are
  except for the shared edits that the issue names.
- After a rejection, the owner can ask again without a change, because the
  objection may be settled in a conversation.
- Discarding or changing the draft is how an owner takes back a request. There is
  no separate action.
- If nobody can approve in an emergency, an administrator switches the setting
  off. There is no other way around the approval.
- Out of scope: Teams or e-mail messages, more than one approver, comments on
  single changes, and assigning the role or switching approval on (#297).
