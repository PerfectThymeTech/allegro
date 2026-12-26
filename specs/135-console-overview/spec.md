# Feature Specification: Console v2 Overview

**Feature Branch**: `marvinbuss-console-v2-overview-page`

**Issue**: #135 · Parent #176

**Created**: 2026-12-25

**Status**: Draft

**Input**: Replace the welcome links at `/` in the Console v2 shell with an Overview
that says what is live and whether the service and both models answer.

```sdd-scope
{
  "repair": false,
  "expected": "Editors and testers opening the Console v2 home page see what is live and whether the conversation service, text model and voice model answer.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors and testers see a new home page in the v2 shell"},
    "intentChanged": {"value": "yes", "fact": "The v2 home page shows live state instead of the approved welcome links"},
    "interaction": {"value": "yes", "fact": "A new page with Refresh and Retry replaces the v2 welcome cards"},
    "interface": {"value": "no", "fact": "No endpoint or versioned contract is added or changed"},
    "data": {"value": "no", "fact": "Nothing is stored; both reads are read-only"},
    "access": {"value": "yes", "fact": "Testers, whose browsers are refused the configuration today, can see its revision number and whether anything is live"},
    "security": {"value": "no", "fact": "No new endpoint, role, credential or trust boundary; the configuration itself stays closed to testers"},
    "privacy": {"value": "no", "fact": "Only host labels, model names, regions, states and times are shown"},
    "breaking": {"value": "no", "fact": "The legacy Dashboard, the default everywhere, keeps its content"},
    "destructive": {"value": "no", "fact": "The page never changes or deletes anything"},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the welcome links"}
  }
}
```

## Clarifications

### Session 2026-12-25

[Answers to P135-1](https://github.com/PerfectThymeTech/allegro/pull/324#issuecomment-8075458629), posted under
@marvinbuss's standing delegation to apply the recommended options:

- Q1: Does the Overview follow the issue's images? → A: yes, structure and reading order.
- Q2: Does this page need a new diagram? → A: not required.
- Q3: When is nothing live yet? → A: when the active revision has no enabled community.
- Q4: How does a slow load offer Retry? → A: it becomes a failure with Retry within ten seconds.
- Q5: Which state has a reachable model with no recorded call? → A: Healthy, "no call yet".

[Answer to P135-2](https://github.com/PerfectThymeTech/allegro/pull/324#issuecomment-8076139168), after testers' browsers proved to be refused the
configuration, posted under the same delegation:

- Q7: How does a tester see the live revision? → A: the server gives editors and
  testers only the revision number and whether anything is live.

Visual decision: header with the live revision, then one Service health card with
"Checked", Refresh and three divided rows (icon, title, detail, time, state).
Reading order: header, card heading, Refresh, conversation service, text model,
voice model ([Q1](https://github.com/PerfectThymeTech/allegro/pull/324#issuecomment-8075458629)).

Diagram decision: not required

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See what is live and what answers (Priority: P1)

An editor or tester signs in to the v2 shell and sees the live revision and the
health of the service and both models at once. After a reported outage they
press **Refresh** and learn which services answered.

**Independent Test**: Open `/` in the v2 fixture with the service up, down and
with a failed or old call, then press **Refresh** with the keyboard.

Acceptance scenarios: new cases for the v2 home page

1. **Given** a live revision and answering services, **When** an editor or a
   tester opens `/`, **Then** the header names the revision and Service health
   shows three rows, each with a short detail, a time and one state.
2. **Given** an unreachable conversation service, **When** the page loads,
   **Then** that row is **Unreachable** and both models are **Not checked**.
3. **Given** the page is open, **When** the user presses **Refresh**, **Then**
   one fresh check runs, progress shows, focus stays and the result is announced.
4. **Given** the live revision can't be read, **When** the page loads, **Then**
   the header says so and Service health still shows its result.
5. **Given** a user with neither role, **When** they open `/`, **Then** they
   see **No access** and the server refuses them the live revision.

### Edge Cases

- A failed status read shows a safe message with **Retry**, never old states.
- When several states apply, show the most serious: Unreachable, then Last call
  failed, then Idle, then Healthy.
- On narrow screens and at 200% zoom the card stays readable without
  horizontal page scrolling.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: In the v2 shell `/` MUST show the Overview to editors and testers.
  Users with neither role MUST keep today's **No access** and load no Overview
  data. The legacy Dashboard MUST keep its content.
- **FR-002**: The header MUST state the live revision, that nothing is live yet
  (the active revision has no enabled community), or that it can't be read. A failure there MUST NOT hide Service health.
  The server MUST give the live revision only to editors and testers, and give
  this page nothing else from the configuration, which testers still can't read.
- **FR-003**: Service health MUST list the conversation service, text model and
  voice model, each with a short detail, the last check or call, and one state
  in words: Healthy, Idle, Last call failed, Unreachable or Not checked. Idle
  starts after 72 hours without a call; a reachable model with no recorded call is
  Healthy with "no call yet". If the conversation service is
  unreachable, the models are Not checked. Show only host labels, model names,
  regions, states and times, in the browser's time zone.
- **FR-004**: **Refresh** MUST use today's fresh check within its existing cache
  and limits, show progress, keep focus and announce the result. A failure,
  including a load that takes ten seconds, MUST offer **Retry**. The page MUST NOT refresh by itself.
- **FR-005**: The card grid MUST adapt from four columns to two to one and take
  later cards without redesign; empty slots take no space. The page MUST work by
  keyboard and meet the existing contrast rules in both themes.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For each of the five states, a user can name the affected service
  from the Overview text alone, without colour and without opening Status.
- **SC-002**: One keyboard journey (open, Refresh, failure, Retry) succeeds in
  both themes.
- **SC-003**: Every legacy page is unchanged, and testers still can't read the
  configuration.

## Assumptions

- Last-call times come from today's status data and may clear when the service
  restarts, until #118 stores them.
- The v2 shell stays off by default; nothing here activates or deploys it.
- Out of scope: live conversations (#147), counts and time range (#148), latency
  (#149), traffic and routing (#161), release and attention cards (#173), draft
  changes (#129), time-zone preference (#168) and retiring Status (#153).
