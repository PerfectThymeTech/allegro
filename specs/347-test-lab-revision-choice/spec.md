# Feature Specification: Test Lab revision choice

**Feature Branch**: `copilot/test-lab-console-v2`

**Issue**: #347 · Parent #176

**Created**: 2026-12-27

**Status**: Draft

**Input**: Add a Revision choice to the Test Lab header in Console v2, so that an
editor can test their own draft and testers can test an earlier revision, without
either of them ever reaching a caller.

Today a test always runs on the published revision. An editor has to publish a
change before they can hear its effect, and nobody can check whether a problem
already existed in an earlier revision.

```sdd-scope
{
  "repair": false,
  "expected": "In Console v2 an editor can test their own draft and testers can test an earlier revision, while callers and every other session keep using the published revision.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Testers and editors in Console v2 see a new Revision list and new notices."},
    "intentChanged": {"value": "yes", "fact": "Until now a test always ran on the published revision."},
    "interaction": {"value": "yes", "fact": "New Revision list, restart question, problem list and a note about a changed draft in the Session tab."},
    "interface": {"value": "yes", "fact": "The start permit gains an optional revision choice, and management gains a read endpoint for the conversation service."},
    "data": {"value": "yes", "fact": "Short-lived copies of drafts and new audit records are stored."},
    "access": {"value": "yes", "fact": "Testers without the editor role can now list and test earlier revisions. Drafts stay with their owner."},
    "security": {"value": "yes", "fact": "Unpublished configuration reaches the conversation service through the signed permit and a new endpoint, and must never reach a caller or another person."},
    "privacy": {"value": "yes", "fact": "Audit records name the person who tested. They hold no configuration text or conversation content."},
    "breaking": {"value": "no", "fact": "A permit without a choice works as before, and the existing endpoint is unchanged."},
    "destructive": {"value": "no", "fact": "Only the new copies are deleted, once their session has ended. Drafts and revisions are never changed."},
    "irreversible": {"value": "no", "fact": "Console v2 and per-user drafts are off everywhere, and the change can be reverted."}
  }
}
```

Acceptance scenarios: US1 1-8, US2 1-7 and US3 1-7 below are new cases.

Visual decision: the header in the issue's image without the buttons of #158 and #160. Reading order: title, **Revision**, **Voice**, **New session**. Revision looks and behaves like Voice. Its list shows the own draft first, then the live revision, then earlier ones, newest first, with "Show more" at the end.

Diagram decision: required

One sequence diagram in the architecture guide shows how a frozen copy gets from
the draft to one test session and is deleted, and where a request is refused.

## Clarifications

### Session 2026-12-27

Q1 to Q4 were answered in [this comment](https://github.com/PerfectThymeTech/allegro/pull/419#issuecomment-8109674654).
They were decided by Copilot under @marvinbuss's
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
and posted from his account. They aren't personal decisions by him.

- Q: What may a tester without the editor role see about earlier revisions? → A:
  Number and publish date. No names of colleagues, titles or release notes (P347-1
  Q1: A; FR-001)
- Q: May an editor test a draft that is behind live or changes platform rules? → A:
  Yes, and the page says so. All checks of the content still apply (P347-1 Q2: A;
  FR-004)
- Q: What happens when an earlier revision no longer passes today's checks? → A: The
  test is refused with a clear message. Editors also see the reasons (P347-1 Q3: A;
  FR-006)
- Q: What does the outcome in the audit record cover? → A: One record for each
  request, written before the test starts: allowed or refused, with a reason code
  (P347-1 Q4: A; FR-012)

Q10 was answered in [this comment](https://github.com/PerfectThymeTech/allegro/pull/419#issuecomment-8109946488),
in the same way: decided by Copilot under the standing instruction, not a personal
decision by @marvinbuss.

- Q: Which tools may a test on a draft or an earlier revision use? → A: Only tools that
  both the tested and the live revision allow and that aren't blocked. The page says
  so in one sentence before the start, only when it matters, and names the tool
  (P347-2 Q10: A; FR-006, FR-016, SC-001)

## User Scenarios & Testing *(mandatory)*

The Test Lab works as approved in [#346](../346-test-lab-page/spec.md) and
[#142](../142-test-lab-voice-session/spec.md). The scenarios below cover what is
new.

### User Story 1 - Test my own draft (Priority: P1)

An editor tests an unpublished change by text or voice. Callers notice nothing.

**Why this priority**: Without it, every experiment reaches callers.

**Independent Test**: Change an agent in a draft, test the draft and see the
change. Check that a second tester still gets the live revision.

1. **Given** an editor with a draft, **when** they open **Revision**, **then**
   the list also shows their draft with its number of changes. The live revision
   is selected at first.
2. **Given** the draft is selected, **when** a test starts, **then** the server
   checks the draft with the same rules as a publish, freezes a copy, and the
   session runs on that copy.
3. **Given** a draft with problems, **when** a test starts, **then** no session
   starts and the page lists what is wrong.
4. **Given** a session on a draft, **when** the draft changes or is discarded,
   **then** the session keeps its copy, and the Session tab says that the draft
   has changed since.
5. **Given** a running session, text or voice, **when** the tester picks another
   revision, **then** the restart question of #142 appears. Cancel keeps the
   session and the old choice.
6. **Given** a session on a draft has ended, **when** a few minutes have passed,
   **then** its copy no longer exists, also after a crash.
7. **Given** an editor without a draft, **when** they open the list, **then** it
   shows no draft.
8. **Given** a draft that is behind the live revision or changes platform rules,
   **when** the editor tests it, **then** the test starts and the page says so.

### User Story 2 - Test an earlier revision (Priority: P1)

A tester checks whether a problem is new.

**Why this priority**: It shows whether a change caused a problem.

**Independent Test**: Publish two revisions that behave differently, test the
earlier one, and see the old behavior.

1. **Given** the Test Lab header, **when** a tester opens **Revision**, **then**
   it lists the live revision and earlier ones, newest first, 20 at a time.
2. **Given** an earlier revision is selected, **when** a test starts, **then**
   that session runs on it, and the Session tab names it.
3. **Given** a tool that is blocked today, **when** the tested revision allows
   it, **then** it stays blocked in the test.
4. **Given** the tester starts a test without a choice, **when** the session
   runs, **then** it uses the live revision, as today.
5. **Given** the list can't be loaded, **when** the tester looks at **Revision**,
   **then** it is disabled and says why. Tests on the live revision still work.
6. **Given** an earlier revision that no longer passes today's checks, **when** a
   test starts, **then** no session starts, and the page says that this revision can
   no longer be tested. An editor also sees the reasons.
7. **Given** a draft or an earlier revision that allows a tool the live revision
   doesn't, **when** the tester picks it, **then** one sentence before the start says
   that this tool can't run in the test, and the server refuses its use. Without such
   a tool, no sentence appears.

### User Story 3 - Drafts never leak (Priority: P1)

A security reviewer can rely on drafts reaching only their owner's own test.

**Why this priority**: This is a security boundary.

**Independent Test**: Try each forbidden use below against the server directly,
without the page.

1. **Given** a tester without the editor role, **when** they list or request a
   draft, **then** none is listed and the server refuses.
2. **Given** another person's draft, **when** an editor asks for it, **then** the
   server refuses, and the answer doesn't reveal whether that draft exists.
3. **Given** a frozen copy, **when** another session, another person or a publish
   tries to use it, **then** it is refused.
4. **Given** a public conversation, **when** it names a copy or a revision,
   **then** it is refused.
5. **Given** the conversation service can't read the copy, or the content doesn't
   match the signed fingerprint, **when** a session starts, **then** it is
   refused with a clear message and doesn't fall back to the live revision.
6. **Given** a session on a draft or an earlier revision, **when** other sessions
   start or run, **then** they keep using the live revision.
7. **Given** the audit record can't be written, **when** such a test is
   requested, **then** it doesn't start.

### Edge Cases

- A new revision goes live while the page is open: "live" then means the new one
  for the next session. A running session keeps its revision.
- The selected draft is published or discarded: the choice returns to the live
  revision, and the page says so.
- The person signs out or loses the role that a test needs: the session ends as
  today. Losing the editor role also ends a session on a draft.
- Picking the revision that is already in use changes nothing and asks nothing.
- The copy can't be deleted when the session ends: it expires by itself.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 - List**: The Test Lab header MUST have a **Revision** button that
  shows what the next session uses, and a list with the live revision, earlier
  published revisions (newest first, 20 at a time) and, for an editor who has
  one, their own draft with its number of changes. It MUST start on the live
  revision. In this list, a tester without the editor role MUST receive only the number
  and publish date of each revision: no names of colleagues, titles or release notes.
- **FR-002 - Effect**: A choice MUST apply only to the tester's own text and
  voice sessions, until they change it, or leave or reload the page. It MUST NOT
  change the live revision, a draft, or any other session.
- **FR-003 - Restart**: Picking another revision while a text or voice session
  runs MUST ask first, as in #142. While a session starts or stops, or when the
  list can't be loaded, **Revision** MUST be disabled and say why.
- **FR-004 - Draft check**: Before a test on a draft, the server MUST check the
  draft with the same rules as a publish. If it has problems, no session MUST
  start and the page MUST list them. A draft that is behind the live revision, or
  that changes platform rules, MAY be tested, and the page MUST say so.
- **FR-005 - Frozen copy**: The session MUST use a copy that never changes. The
  Session tab MUST say when the draft has changed since. A copy MUST work only
  for the session it was made for, MUST NOT be publishable, and MUST be deleted
  when the session ends. It MUST expire by itself within 15 minutes of being made.
- **FR-006 - Earlier revision**: A published revision MUST be tested as published,
  except for the tools that FR-016 excludes. If it no longer passes
  today's checks, the test MUST be refused with a clear message, and an editor MUST
  also see the reasons.
- **FR-007 - Ownership**: Only an editor MUST be able to test a draft, and only
  their own. The server MUST enforce this on every request; hiding it on the page
  isn't enough.
- **FR-008 - Permit**: The choice MUST travel only in the signed, single-use
  start permit of a test, naming a published revision, or a copy with its
  fingerprint. Without a choice the permit MUST stay as it is today. Public
  conversation endpoints MUST refuse a choice.
- **FR-009 - Reading**: The conversation service MUST read the tested revision or
  copy with its own identity, through an endpoint that serves nothing else and
  nobody else. The existing endpoint MUST keep returning only the live revision.
  Reading MUST fit into the ten-second start limit. A release note MUST NOT be
  sent along, as [#166](../166-release-publish-card/spec.md) requires.
- **FR-010 - Refusal**: When the content is missing, expired, unreadable or
  doesn't match the fingerprint, the session MUST be refused with a clear message
  and MUST NOT use another revision instead.
- **FR-011 - Isolation**: The tested content MUST be used for its session only.
  It MUST NOT become the current revision or enter what other sessions share.
- **FR-012 - Audit**: Each request to test a draft or an earlier revision MUST have
  one audit record with the person, the revision or copy, the time and the outcome:
  allowed or refused, with a reason code and without configuration text. It MUST be
  written before the test starts. If it can't be written, the test MUST NOT start.
- **FR-013 - Logs**: Logs MUST name ids only, never configuration text.
- **FR-014 - Use**: The new controls MUST work with the keyboard and a screen
  reader, and in both themes and the narrow layout.
- **FR-015 - Off**: Console v2, per-user drafts and this feature MUST stay
  switched off in every environment.
- **FR-016 - Tools**: A test on a draft or an earlier revision MUST use a tool only if
  both the tested and the live revision allow it for that agent and it isn't blocked.
  If the tested revision allows a tool that live doesn't, the page MUST say in one
  sentence before the start that this tool can't run in the test, and MUST name it. This
  sentence is the only place where this feature gives a tool name to a tester without
  the editor role. Without such a tool, the page MUST NOT show it. The guide MUST
  explain the rule.

### Key Entities

- **Revision choice**: what the next test runs on: live, an earlier revision or
  the own draft. It is never saved.
- **Frozen copy**: the unchanging copy of one draft for one test session, with an
  id and a fingerprint. It expires by itself.
- **Start permit**: the signed, single-use permission to start one test. It can
  now carry a revision choice.
- **Test audit record**: who tested which revision or copy, when, and the outcome.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An editor hears a draft change in a conversation without
  publishing, in every tested case. The exception is a tool that live doesn't allow:
  it never runs in a test.
- **SC-002**: Every attempt in the tests to use another person's draft, another
  session's copy, or a choice in a public conversation is refused.
- **SC-003**: In all tests, other sessions that run beside a draft test use the
  live revision.
- **SC-004**: No copy can be read 15 minutes after it was made, even if nothing
  deleted it.
- **SC-005**: Every changed fingerprint, expired copy and failed audit write in
  the tests prevents the session.
- **SC-006**: Tests without a choice, public conversations and today's console
  behave as before in all their existing tests.

## Assumptions

- "Draft R14" in the image means the number the draft would get if it were
  published now. It can change when someone else publishes first.
- The voice choice of #142 stays when the revision changes. The list then marks
  the voice of the chosen revision, and "Published voice" means the voice of the
  published revision being tested.
- A conversation tested on a draft can't be continued after its session, as
  Test Lab doesn't continue ended conversations today. Its text history and an
  optional recording are kept under today's rules.
- The restart question covers text sessions too, because the issue says "a
  session". This differs from the voice choice, which doesn't affect text.
- The tests use synthetic drafts, because per-user drafts are off (#298).

## Out of Scope

- Editing and publishing drafts (#129, #154, #166), testing other people's
  drafts, comparing two revisions (#159), and saving to a dataset or simulated
  callers (#158, #160).
- Switching on per-user drafts (#298) or Console v2 (#297).
