# Feature Specification: Console v2 Channels service health and text explainer

**Feature Branch**: `copilot/feature-console-v2-channels-service-health`

**Issue**: #153 · Parent #176

**Created**: 2026-12-26

**Status**: Draft

**Input**: Show live service health in the Service section of Channels, explain
how a text turn is built, and retire the separate Status page in the Console v2
shell. Keep the legacy console unchanged.

Today the Service section lists four fixed deployment values, the Text section
has no explainer, and Status is a page of its own.
Expected: an editor sees in Channels whether the conversation service and both
models answer and can check again, learns how a text turn is built, and an old
Status bookmark leads to Overview.

```sdd-scope
{
  "repair": false,
  "expected": "In the v2 shell an editor sees live service health and the parts of a text turn in Channels, and /status leads to Overview.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors see new content in Channels, and editors and testers lose the Status page in the v2 shell."},
    "intentChanged": {"value": "yes", "fact": "Issue #153 asks for live health, a text explainer and a retired Status page; the approved spec of #137 excludes them."},
    "interaction": {"value": "yes", "fact": "Service gains Refresh, Retry, loading and failure states; Text gains an explainer; a navigation entry goes away."},
    "interface": {"value": "no", "fact": "The existing status answer is used unchanged; issue #153 rules out a new API."},
    "data": {"value": "no", "fact": "Nothing new is stored; the status answer and its cache stay as they are."},
    "access": {"value": "no", "fact": "Status stays readable by editors and testers and Channels by editors; no role or server check changes."},
    "security": {"value": "no", "fact": "No new endpoint, credential or trust boundary."},
    "privacy": {"value": "no", "fact": "Only host names, deployment names, a region, states and times that the Status page already shows."},
    "breaking": {"value": "no", "fact": "The v2 shell is off by default, the old address leads to Overview, and the legacy page and route stay."},
    "destructive": {"value": "no", "fact": "The feature only reads."},
    "irreversible": {"value": "no", "fact": "Reverting the change brings the page back; no data depends on it."}
  }
}
```

Acceptance scenarios: US1 1-4, US2 1-2 and US3 1 below are new cases.

## Clarifications

### Session 2026-12-26

[Reply to P153-C1](https://github.com/PerfectThymeTech/allegro/pull/361#issuecomment-8086274796), decided by Copilot under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) to apply the recommended options. These are not
personal decisions of @marvinbuss.

- Q1: Which layout do Service and the text explainer use? → A: one health card
  with a row per service and **Refresh** in its header; the explainer in a
  right-hand column as in Voice, below the settings on narrow screens.
- Q2: Does the design need a diagram? → A: no.
- Q3: Where do the Status facts that Overview leaves out appear? → A: only in
  Channels. Overview stays as it is, so testers see each state and the last
  calls there but not the other details. The documentation says so.

Visual decision: Q1 A, one health card with a row per service and Refresh in its header; the text explainer in a right-hand column as in Voice, stacked below the settings on narrow screens.

Diagram decision: not required

## Replaced rules

This specification replaces these rules of [#137](../137-channels-page/spec.md)
for the v2 shell. Its other rules still apply.

- FR-004, "Service today's read-only values": Service shows live health instead
  of the four fixed deployment values (FR-001, FR-003).
- FR-003 and the visual decision, explainer for Voice only: Text has one too
  (FR-006). Handovers and Service still have none.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See whether the services answer (Priority: P1)

An editor opens the Service section, sees the state of the conversation service,
the text model and the voice model, and checks again.

**Why this priority**: It is the main outcome, and Status can only be retired
once its facts are available elsewhere.

**Independent Test**: Open Service with all services up, then with the voice
model down, and refresh by keyboard.

1. **Given** every service answers, **When** an editor opens Service, **Then**
   each of the three shows its state in words, its last check and, for the
   models, its last call.
2. **Given** one model does not answer, **When** the editor chooses **Refresh**,
   **Then** that model shows as unreachable and the others keep their own state.
3. **Given** a refresh within the server's limit, **When** the editor chooses
   **Refresh** again, **Then** the latest known answer and its check time show,
   without an error.
4. **Given** the check itself fails, **When** Service shows the failure and the
   editor chooses **Retry**, **Then** a new check runs, and unpublished settings
   are kept.

### User Story 2 - Follow an old Status bookmark (Priority: P1)

An editor or tester with an old Status bookmark still finds out whether the
services answer.

**Why this priority**: The old address must not become a dead end.

**Independent Test**: Open `/status` as an editor, a tester and signed out, in
both shells.

1. **Given** the v2 shell, **When** an editor or tester opens `/status`,
   **Then** Overview opens with the Service health card, showing each state and
   the last calls, and the navigation has no Status entry.
2. **Given** the legacy shell, **When** they open `/status`, **Then** the Status
   page shows today's content.

### User Story 3 - Understand how a text turn is built (Priority: P2)

An editor sees which instructions an agent gets in a text conversation and where
to change each of them.

**Why this priority**: It prevents edits in the wrong place, but blocks no task.

**Independent Test**: Open Text and read the order and the places.

1. **Given** the Text section, **When** it opens, **Then** the explainer lists
   text platform rules, text global prompt, agent prompt and text addition, in
   that order, the first two edited on this page and the last two in Agent
   Studio, and says that empty parts are left out.

### Edge Cases

- The conversation service does not answer: it shows as unreachable with the
  last success if one is known; both models show as not checked, not as failed.
- A model answers but was never called, its last call failed, or its last call
  is old: the words are those of the Overview card.
- Channels cannot load the settings: the whole page shows its existing failure
  and **Retry**, as today. Overview still shows service health.
- A signed-out visitor opens `/status` in the v2 shell: sign-in leads to Overview.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: In the v2 shell, Service MUST show the conversation service, the
  text model and the voice model, each with its state in words and its last
  check, and for the models the last call and its result. States and their
  meaning MUST match the Overview Service health card.
- **FR-002**: Service MUST offer **Refresh**, which follows today's server limit
  and cache. The page MUST NOT refresh by itself on a timer.
- **FR-003**: Service MUST show every fact of today's Status page: service host,
  deployment, region, state, last check, last call and, while the conversation
  service is unreachable, its last success. The Overview card stays unchanged,
  and the documentation MUST say that the details it omits are in Channels, for
  editors.
- **FR-004**: Neither place may show a secret, key, token or full URL, or the
  environment's default settings and limits.
- **FR-005**: In the v2 shell, Status MUST leave the navigation and `/status`
  MUST lead to Overview for editors and testers. The legacy Status page, its
  content and its route MUST stay unchanged.
- **FR-006**: Text MUST explain how a text turn is built: platform rules, global
  prompt, agent prompt and text addition, in that order, and where each is edited.
- **FR-007**: Service MUST show loading and failure clearly, with **Retry**. A
  failed health check MUST NOT block the other sections or lose unpublished edits.
- **FR-008**: The new content MUST work by keyboard, announce a finished check,
  meet the existing contrast rules in both themes and not depend on colour.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Using only the keyboard, in both themes, an editor can open
  Service, read all three states and check again.
- **SC-002**: Every fact on today's Status page is found in Service, and no
  secret, key, token or full URL appears in Service or Overview.
- **SC-003**: `/status` opens Overview for editors and testers in the v2 shell
  and today's page in the legacy shell.

## Assumptions

- The status answer records no call for the conversation service, so it shows
  the last check, plus the last success while it is unreachable.
- Live health replaces the four fixed values in Service, which repeat the same
  hosts, deployments and region.
- Already decided in #153: `/status` leads to Overview for everyone, and the
  section menu has no warning chip.
- Out of scope: other settings (#137), the Overview card itself (#135), voice
  samples (#152), a section address (#134), telephony, and activating v2 (#297).
