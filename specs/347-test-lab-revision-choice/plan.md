# Implementation Plan: Test Lab revision choice

**Branch**: `copilot/test-lab-console-v2` | **Date**: 2026-12-27 | **Spec**: [#347](spec.md)

## What must never happen

Each line has a test in [tasks.md](tasks.md). Everything below serves this list.

| | Never | What prevents it |
| --- | --- | --- |
| N1 | A public conversation, an evaluation run or a test without a choice uses a copy or another revision | Only a signed Test Lab permit can name one. Public requests refuse the field, and a permit with `origin` and a choice is invalid |
| N2 | A copy is used twice or by another session | The browser never names a copy. The server makes one for each ticket, and the ticket works once |
| N3 | Someone tests another person's draft | The request says only "my draft". The server takes the owner from the session |
| N4 | A copy stays after its session | It is deleted when the session ends and unreadable after 15 minutes in any case |
| N5 | A copy is published, listed or restored | It is a separate kind of item that no revision or draft reader accepts |
| N6 | A test changes what others use | The tested content is handed to one session and never enters the shared cache |
| N7 | A test silently runs on something else | Every failure refuses the session. Nothing falls back to the live revision |
| N8 | A test runs without its audit record | The record is written before the copy and the permit |

## Summary

Add one optional field, `revision`, to the signed start permit. It names a
published revision or a frozen copy, with its fingerprint. The runtime reads that
content through a new endpoint, checks it and pins it for this session only. In
Test Lab, a **Revision** picker sets the choice.

Rationale: the permit is already signed, single use and limited to one session,
so a choice inside it can't reach callers or other testers. The runtime already
computes a fingerprint of what it runs (`policyHash`), so no new signature is
needed. [Rejected alternatives](research.md).

## Technical Context

Python 3.15, FastAPI and Reflex, with pytest and Playwright. One new internal
endpoint and one new kind of stored item. No new setting, dependency or
infrastructure.

Flow: open `/test` → pick a revision (optional) → start → the browser sends the
choice with the ticket request → management checks the person and the content,
writes the audit record, freezes a copy if it is a draft, and signs → the runtime
checks the permit, reads the content, compares the fingerprint and starts → the
session ends and management deletes the copy. Picking another revision in a
running session asks first.

Layout: **Revision** sits left of **Voice** in the page header and looks like it.
Its list has the own draft first, then live, then earlier revisions with **Show
more**. Notices (behind live, platform rules, problems, "no longer available", and
the sentence on tools) stand below the header. The Session tab names the revision and says when the draft
has changed since.

Reading order: header with **Revision**, **Voice** and **New session**, notice,
session bar, thread, composer, side panel with the Session tab.

Accessible use: the picker is a labeled list that works with the arrow keys. While
disabled, its reason is visible text linked to the button. The restart dialog
takes the focus, Escape cancels, and focus returns to **Revision**. Notices are
announced once. "Live" and "Draft" are words, not only colors.

Diagram: one sequence diagram in `docs/architecture.md`, from the ticket to the
deleted copy, with the refusals.

Diagram index: no separate index exists for `docs/`. The new section in
`docs/architecture.md` is linked from `docs/conversation-endpoints.md` and
`docs/configuration-guide.md`.

Checks: failing tests first, only for what can break: N1 to N8, expiry, changed
fingerprints, a failed audit write, mixed versions, restart and what each role
receives. One browser journey uses the keyboard in both themes. Browser tests wait
for what the page shows. See [validation](quickstart.md).

## Design

### Permit and ticket ([contract](contracts/start-permit-revision.md))

- The browser sends `{"kind": "draft"}` or `{"kind": "published", "revisionId": …}`,
  or nothing for live. It can't name a copy: a request with a copy's id is refused.
- The permit carries `revision: {id, fingerprint}` for both kinds, left out when
  unset. Today's permits stay byte for byte the same.
- The ticket route works in this order: person → role → content → today's checks →
  audit record → copy → sign. The ten-second limit covers all of it, and the
  identity is checked again before the audit record.
- Repeating a request with the same id returns the same ticket. Another choice
  under that id is a conflict (409).
- The console's application token (used by automated checks) can't choose a
  revision. It keeps its narrow path (decision S-14).

### Checks

- A draft goes through the publish checks against the live revision. Being behind
  live or changing platform rules doesn't stop it; the page says so (Q2).
- An earlier revision goes through the checks that a restore uses today, moved into
  one small function that needs no drafts (Q3).
- The ticket answers with a fixed code only. For an editor, the page's server-side
  state runs the same check and lists the reasons. A tester gets the short message.

### Frozen copy ([data model](data-model.md))

- It lives in the draft partition as its own kind, with a random id, the owner's
  digest, the draft version it came from, and an expiry 15 minutes after it was
  made. Every read checks the expiry itself and doesn't rely on the store's cleanup.
- The console socket deletes it when the session ends, however it ends. A copy whose
  ticket is never used, or a crash, is covered by the expiry.
- A text session reads its copy again for each message, because the runtime starts
  each turn afresh. All those permits come from the one ticket.
- Without a draft store, which is every environment today, a draft choice is
  refused and earlier revisions work.

### Runtime ([contract](contracts/runtime-test-revision.md))

- After its usual check of the live configuration, the runtime reads the named
  content with its own identity and without following redirects. It compares the
  id and the fingerprint with the permit.
- The result is passed to the admission as this session's snapshot. The admission
  refuses a permit that names a revision without one. The shared cache is never
  written.
- The console also refuses a session whose `ready` message names another revision
  than the permit.

### Tools

- A tool call on a copy looks up the copy as the pinned content. The existing rule
  stays: the tool must be allowed in the tested content **and** in the live
  revision, and must not be blocked (Q10). So a tool that live doesn't allow can't
  run in a test on a draft or an earlier revision.
- When the tester picks such a revision, `mgmt/services/test_revisions.py` compares
  each tool that it grants to an agent with live, by the same conditions as the rule.
  If some would be refused, the page shows one sentence that names those tools: "Some
  agents can't use *Refund lookup* in this test, because the live revision doesn't
  allow it for them." Otherwise it shows nothing. There is no table and no dialog, and
  the sentence names no agent. The guide explains the rule.

### Page

- New modules hold the picker, the restart dialog and the list. The server decides
  what each role receives: in the list, a tester without the editor role gets number
  and date.
- Names, idle time and tools in the Session tab and the turn trace (#409) come from
  the tested content, through the same `Facts` that #409 extends.
- While a session on a draft runs, the page's server-side state compares the
  draft's version with the copy's every 15 seconds.

Impact: Test Lab in Console v2, the ticket route, one new internal endpoint, the
permit, the runtime's start, tool lookups for copies, the audit record's fixed
values. Callers, today's console, evaluation runs, publishing and drafts keep
their behavior. #409 changes the same page and merges first.

Rollout: runtime first, then management. The tables in the contracts show that an
older runtime refuses a permit with a choice and an older console never sends one.
v2 and drafts stay off everywhere.

Success and failure checks: success is that a tested session names the chosen
revision while a session beside it names the live one. Failure shows as a refused
ticket or start in today's logs and metrics, with ids and codes only, and as a
message on the page. No new alert is needed while v2 is off.

Recovery: revert the commits, management first. Copies expire within 15 minutes, so
nothing needs to be migrated. Audit records stay. To stop the feature without a
revert, use today's console: it never sends a choice.

## Constitution Check

**Before design.** Enhanced (X): the permit, an internal endpoint, stored drafts
and access change. Three independent reviews are due before approval: security,
privacy, and the owner of the management page.

**Deferral, to be decided with the approval.** Nothing counts as deferred before
a decision on the pull request.

| Item | Test Lab part | Draft part |
| --- | --- | --- |
| Why it stays inactive | Only v2 can send a choice, and v2 is selected in no environment | Drafts exist only in the synthetic test host |
| Proof | No checked-in environment, default or image selects v2; permits without a choice are unchanged | Live composition wires no draft store, so a draft choice is refused |
| Deferred reviews | Security, privacy, management page owner | Security, privacy: the runtime reads frozen copies of drafts, and their 15-minute life |
| Owner and place | @marvinbuss, in [#299](https://github.com/PerfectThymeTech/allegro/issues/299) | @marvinbuss, in [#298](https://github.com/PerfectThymeTech/allegro/issues/298) |
| Due | Before v2 is first switched on (#297) or any affected live work | Before drafts are switched on anywhere |

#298 asks to verify "no tester or runtime draft reads or new privileges". This
feature adds one such read, of frozen copies only, so that item must be judged
again there. Pull request reviews aren't deferred.

**Threats and failures** beyond N1 to N8.

- *Someone guesses revision ids.* Only signed-in testers can ask. The answer for an
  unknown id is the same as for one that isn't a revision.
- *The new endpoint is called by a person or another service.* It accepts only the
  runtime's identity, and only ids of revisions and unexpired copies.
- *The content was changed in the store.* The fingerprint in the signed permit no
  longer matches, and the session is refused.
- *The editor role is removed during a draft test.* The session ends. Today's check
  during a session asks for the editor role only while testing needs both roles
  (`TESTER_ONLY_TESTS` off). So a draft session gets its own check of the editor role,
  whatever that switch says.
- *The records keep a trace.* The conversation record of a draft test holds the
  copy's id and the draft's next number, never the draft's text. The conversation
  itself is kept under today's rules.

**After design.** No exception needed. Access is decided on the server (II), docs
change with the code (III), boundaries between services stay (IV), tests come first
(IX), code waits for approval (XI), and keyboard, screen reader and both themes are
covered (XVII). The new modules each have one use, and no setting is added (XVI).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, access, security, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

## Project Structure

`mgmt/` is `code/management/management_app/`, `run/` is
`code/backend/src/caller_runtime/`.

New:

- `mgmt/services/test_revisions.py`: check, freeze, read and delete what a test runs on.
- `mgmt/adapters/test_copies.py`: stored copies.
- `mgmt/api/runtime_test_revision.py`: the read endpoint.
- `mgmt/components/lab_revision.py` and `mgmt/state/test_revision.py`: picker and list.

Small shared edits:

- `run/domain/conversation.py`, `run/adapters/identity.py`,
  `run/adapters/configuration_client.py`, `run/services/admission.py`,
  `run/composition.py`: permit field, read, pin.
- `mgmt/models/test_session.py`, `mgmt/api/test_sessions.py`, `mgmt/composition.py`,
  `mgmt/adapters/text_relay.py`, `mgmt/adapters/backend_connection.py`: ticket,
  wiring, facts, `ready` comparison.
- `run/observability.py`, `mgmt/observability.py`, `mgmt/metrics.py`: the new route's
  template in the fixed lists, never the id in it.
- `mgmt/services/audit.py`: one action and its reason codes.
- `mgmt/services/capability_gateway.py`: pinned content of a copy.
- `mgmt/services/drafts.py`: use the shared check for earlier revisions.
- `mgmt/components/live_audio_js.py`, `mgmt/components/lab_audio_js.py`,
  `mgmt/components/lab_session.py`, `mgmt/state/test_session.py`,
  `mgmt/state/test_console.py`, `mgmt/pages/test_lab.py`, `mgmt/page_registry.py`:
  choice, restart, Session tab.

Docs: `code/contracts/README.md` (the new endpoint), `docs/architecture.md` with the diagram, `docs/security.md` (threat table),
`docs/conversation-endpoints.md`, `docs/configuration-guide.md`, and lines in
`docs/management-frontend.md` and `docs/testing.md` that the change makes wrong.
