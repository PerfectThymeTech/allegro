# Implementation Plan: Console v2 Overview - Live now

**Branch**: `copilot/feature-console-v2-overview-live-now` | **Date**: 2026-12-26 | **Spec**: [#147](spec.md)

## Summary

One small server-side service reads the running conversations through the existing
`RecordClient.live()`, looks up the names and keeps one shared result in memory.
A timer in the v2 frame asks for it; the Live now card and the sidebar badge show
the same state.

Rationale: the live read, its access and its limits already exist (#118), so the
page needs only a role check, names and one shared result.
[Rejected alternatives](research.md).

## Technical Context

Existing Python 3.15 management app with Reflex, pytest and Playwright; it runs as
one replica, so a result in memory is shared by all browsers. No new dependency,
storage, setting, Terraform, runtime change or browser endpoint. The v2 shell stays
off by default.

Flow: a v2 page opens or becomes visible → the timer asks at once, then every
5 seconds on the Overview and every 30 on other pages → the server checks the role
and returns the shared result, reading the runtime only if the last attempt started
at least 5 seconds ago → card and badge update. A hidden tab doesn't ask. Failures
follow [the states](data-model.md#states).

Layout: the card is first in the grid and spans two columns. Left: total, split bar
and legend. Right: up to three rows. At 768 px and below the rows follow the counts.
Service health moves behind it.

Reading order: heading, refresh note, total, voice and text counts, rows.

Accessible use: numbers and rows are text; bar, wave and dots are decorative.
Nothing is a live region, so refreshes stay silent. **Retry** is a native button
and moves focus to the card, because it disappears. The badge is part of the link's
name. Existing animations already stop with reduced motion.

Checks: `ci.py check` for Ruff, types, module and secret checks, `ci.py quick` for
unit tests and `ci.py test` for browser tests. CI runs them all. They cover zero,
two and five conversations, no community, a removed agent, failures before and after
30 seconds, a hidden tab, 50 callers with one read, a user without a role, no
identifier in the browser, and one keyboard journey in both themes. See
[validation](quickstart.md).

## Access change

Impact: in the v2 shell, testers can see the published names of agents and
communities that are in use, and how many conversations run. Editors can already
read the names. No role, endpoint or contract changes; prompts, settings and names
that aren't in use stay closed to testers.

Threats and controls: a caller without a role gets nothing, because every read
checks it on the server. Identifiers and unexpected fields can't leak, because the
service builds its result from [named fields](data-model.md). Many browsers can't
load the runtime, because they share one read.

Cost: at most one small runtime read every 5 seconds and one configuration read
with it, only while someone has a v2 page open.

Rollout: the change ships with the v2 shell, which is off by default everywhere.
Nothing here turns it on, and the legacy shell doesn't start the timer.

Success and failure checks: an editor and a tester get exactly the listed fields; a
session without a role is refused. Proof that it stays off: in the legacy shell the
service isn't created, so no tester can read names there, and no page has the timer,
card or badge; the existing settings and Terraform tests show that v2 needs an
explicit, valid selection. If the read fails, times out or isn't set up, the card
says so within 30 seconds of the last update and Service health keeps working.

Recovery: turn the v2 shell off, or revert the commit. Nothing is stored, so there
is no data to restore.

Deferred review: the independent security review of this access change is proposed
for deferral to #297 ([Q4](spec.md#clarifications)). It becomes effective only with
the approval to implement. The owner is @marvinbuss, and the review must be complete
before v2 is first switched on.

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, access", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

## Constitution Check

Passes before and after design, with one proposed deferral: the design review under
the disabled increment exception (X), described above. The exception fits because v2
is off by default and a revert removes everything.

- II: the role is checked on every read, and the browser gets the least it needs.
- III: the docs change with the code.
- VI: the read has a time limit, one attempt at a time and no retry loop.
- VII: `live.read` is logged with its outcome when that outcome changes, so an
  outage is visible without an entry every 5 seconds.
- IX, XI: tests come first and approval precedes code.
- XVI, XVII: one service and one timer; the card meets WCAG 2.2 AA in both themes.

## Project Structure

All paths are under `code/management/`.

- `management_app/state/live_now.py` (new): the service with the shared result, and
  the state that card and badge read.
- `management_app/components/live_now.py` (new): the card and the timer.
- `management_app/state/overview.py`: make the existing role check public.
- `management_app/composition.py`: create the service next to `OverviewServices`;
  `tests/editor_app.py` does the same for the browser fixture.
- `management_app/observability.py`: allow the event name `live.read`.
- `management_app/pages/overview.py`: place the card first (a few lines).
- `management_app/components/frame.py`: start the timer and give the Overview link
  its live count, like the draft revision (a few lines). #360 and #351 edit this
  file too. `Registry.badges()` stays unchanged and without network use.
- `docs/management-frontend.md`: card, badge and table of states; `docs/testing.md`,
  `docs/security.md` and `docs/runbooks/monitoring.md`: one short entry each.
